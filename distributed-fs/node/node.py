"""
node.py - a storage node

stores chunk data on disk (or in memory for demo)
sends heartbeats to master every few seconds
serves chunks when clients ask for them

run multiple instances with different ports to simulate a real cluster:
  python node.py --port 7001 --node-id node1
  python node.py --port 7002 --node-id node2
  python node.py --port 7003 --node-id node3
"""

import argparse
import threading
import time
import os
import requests
from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
import io

app = Flask(__name__)
CORS(app)

# parse args
parser = argparse.ArgumentParser()
parser.add_argument('--port', type=int, default=7001)
parser.add_argument('--node-id', type=str, default='node1')
parser.add_argument('--master', type=str, default='http://localhost:6000')
parser.add_argument('--host', type=str, default='localhost')
args, _ = parser.parse_known_args()

NODE_ID = args.node_id
NODE_PORT = args.port
NODE_HOST = args.host
MASTER_URL = args.master

# chunk storage - in memory for demo
# in prod this would write to disk
chunk_store = {}  # chunkId -> bytes


def register_with_master():
    """tell master we exist"""
    for attempt in range(5):
        try:
            resp = requests.post(f"{MASTER_URL}/api/nodes/register", json={
                'nodeId': NODE_ID,
                'host': NODE_HOST,
                'port': NODE_PORT
            }, timeout=3)
            if resp.ok:
                print(f"[{NODE_ID}] registered with master")
                return True
        except Exception as e:
            print(f"[{NODE_ID}] registration attempt {attempt+1} failed: {e}")
            time.sleep(2)
    return False


def send_heartbeats():
    """ping master every 3 seconds"""
    while True:
        try:
            requests.post(f"{MASTER_URL}/api/nodes/heartbeat", json={
                'nodeId': NODE_ID
            }, timeout=2)
        except:
            pass  # master might be temporarily unreachable
        time.sleep(3)


# ---- chunk endpoints ----

@app.route('/api/health', methods=['GET'])
def health():
    return jsonify({
        'ok': True,
        'nodeId': NODE_ID,
        'chunksStored': len(chunk_store)
    })


@app.route('/api/chunks/<chunk_id>', methods=['POST'])
def store_chunk(chunk_id):
    """client uploads a chunk to this node"""
    chunk_data = request.data  # raw bytes
    if not chunk_data:
        return jsonify({ 'error': 'no data' }), 400

    chunk_store[chunk_id] = chunk_data
    print(f"[{NODE_ID}] stored chunk {chunk_id} ({len(chunk_data)} bytes)")
    return jsonify({ 'ok': True, 'chunkId': chunk_id, 'size': len(chunk_data) })


@app.route('/api/chunks/<chunk_id>', methods=['GET'])
def get_chunk(chunk_id):
    """client downloads a chunk from this node"""
    if chunk_id not in chunk_store:
        return jsonify({ 'error': 'chunk not found' }), 404

    data = chunk_store[chunk_id]
    return send_file(io.BytesIO(data), mimetype='application/octet-stream')


@app.route('/api/chunks/<chunk_id>', methods=['DELETE'])
def delete_chunk(chunk_id):
    if chunk_id in chunk_store:
        del chunk_store[chunk_id]
    return jsonify({ 'ok': True })


@app.route('/api/chunks', methods=['GET'])
def list_chunks():
    return jsonify({
        'nodeId': NODE_ID,
        'chunks': list(chunk_store.keys()),
        'totalChunks': len(chunk_store)
    })


if __name__ == '__main__':
    print(f"[{NODE_ID}] starting on port {NODE_PORT}")

    # register with master first
    if register_with_master():
        # start heartbeat thread
        hb_thread = threading.Thread(target=send_heartbeats, daemon=True)
        hb_thread.start()
    else:
        print(f"[{NODE_ID}] WARNING: could not register with master, running standalone")

    app.run(host='0.0.0.0', port=NODE_PORT, debug=False)
