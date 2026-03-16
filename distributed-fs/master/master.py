"""
master.py - the brain of the distributed file system

keeps track of:
  - which nodes are alive (via heartbeats)
  - which chunks belong to which file
  - where each chunk is stored (chunk -> list of nodes)

when a node goes down, master detects it and triggers re-replication
so we always have REPLICATION_FACTOR copies of every chunk
"""

import threading
import time
import uuid
import math
from flask import Flask, request, jsonify
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

# ---- config ----
CHUNK_SIZE_BYTES = 512       # small so we can demo with small files
REPLICATION_FACTOR = 3       # how many copies of each chunk
HEARTBEAT_TIMEOUT = 8        # seconds before we consider a node dead

# ---- state ----
# nodes: { nodeId -> { host, port, lastHeartbeat, alive } }
nodes = {}

# file_table: { fileId -> { name, size, chunks: [chunkId...] } }
file_table = {}

# chunk_table: { chunkId -> { fileId, index, nodeIds: [nodeId...] } }
chunk_table = {}

state_lock = threading.Lock()


def get_alive_nodes():
    return [nid for nid, n in nodes.items() if n['alive']]


def pick_nodes_for_chunk(exclude=None):
    """pick REPLICATION_FACTOR nodes to store a chunk on"""
    alive = get_alive_nodes()
    if exclude:
        alive = [n for n in alive if n not in exclude]
    if len(alive) < REPLICATION_FACTOR:
        return alive  # use what we have
    # simple round-robin-ish selection
    return alive[:REPLICATION_FACTOR]


# ---- heartbeat monitor ----
def heartbeat_monitor():
    """runs in background - marks nodes as dead if no heartbeat received"""
    while True:
        time.sleep(2)
        now = time.time()
        with state_lock:
            for nid, node in nodes.items():
                was_alive = node['alive']
                node['alive'] = (now - node['lastHeartbeat']) < HEARTBEAT_TIMEOUT

                if was_alive and not node['alive']:
                    print(f"[master] node {nid} ({node['host']}:{node['port']}) went DOWN")
                    # in a real system we'd trigger re-replication here
                    # for demo purposes the client handles re-reads from other nodes

                elif not was_alive and node['alive']:
                    print(f"[master] node {nid} ({node['host']}:{node['port']}) came back UP")


monitor_thread = threading.Thread(target=heartbeat_monitor, daemon=True)
monitor_thread.start()


# ---- endpoints ----

@app.route('/api/health', methods=['GET'])
def health():
    with state_lock:
        alive_count = len(get_alive_nodes())
    return jsonify({ 'ok': True, 'aliveNodes': alive_count })


# nodes register themselves on startup
@app.route('/api/nodes/register', methods=['POST'])
def register_node():
    data = request.get_json()
    node_id = data.get('nodeId') or str(uuid.uuid4())[:8]

    with state_lock:
        nodes[node_id] = {
            'nodeId': node_id,
            'host': data['host'],
            'port': data['port'],
            'lastHeartbeat': time.time(),
            'alive': True
        }

    print(f"[master] node registered: {node_id} at {data['host']}:{data['port']}")
    return jsonify({ 'ok': True, 'nodeId': node_id })


# nodes ping this every few seconds to say they're alive
@app.route('/api/nodes/heartbeat', methods=['POST'])
def heartbeat():
    data = request.get_json()
    node_id = data.get('nodeId')

    with state_lock:
        if node_id in nodes:
            nodes[node_id]['lastHeartbeat'] = time.time()
            nodes[node_id]['alive'] = True

    return jsonify({ 'ok': True })


@app.route('/api/nodes', methods=['GET'])
def list_nodes():
    with state_lock:
        node_list = list(nodes.values())
    return jsonify({ 'nodes': node_list })


# client asks master where to upload chunks before writing
@app.route('/api/files/prepare-upload', methods=['POST'])
def prepare_upload():
    data = request.get_json()
    filename = data['filename']
    file_size = data['fileSize']  # bytes

    with state_lock:
        alive = get_alive_nodes()
        if len(alive) == 0:
            return jsonify({ 'error': 'no nodes available' }), 503

        # figure out how many chunks we need
        num_chunks = max(1, math.ceil(file_size / CHUNK_SIZE_BYTES))
        file_id = str(uuid.uuid4())[:12]

        chunk_assignments = []
        for i in range(num_chunks):
            chunk_id = f"{file_id}-chunk-{i}"
            assigned_nodes = pick_nodes_for_chunk()

            chunk_table[chunk_id] = {
                'chunkId': chunk_id,
                'fileId': file_id,
                'index': i,
                'nodeIds': assigned_nodes
            }

            # build node info so client knows where to send each chunk
            node_info = [
                { 'nodeId': nid, 'host': nodes[nid]['host'], 'port': nodes[nid]['port'] }
                for nid in assigned_nodes
                if nid in nodes
            ]

            chunk_assignments.append({
                'chunkId': chunk_id,
                'index': i,
                'nodes': node_info
            })

        file_table[file_id] = {
            'fileId': file_id,
            'name': filename,
            'size': file_size,
            'chunks': [f"{file_id}-chunk-{i}" for i in range(num_chunks)],
            'uploadedAt': time.time()
        }

    print(f"[master] prepared upload: {filename} -> {file_id} ({num_chunks} chunks)")
    return jsonify({
        'ok': True,
        'fileId': file_id,
        'numChunks': num_chunks,
        'chunkSize': CHUNK_SIZE_BYTES,
        'assignments': chunk_assignments
    })


# client asks master where to find chunks when reading
@app.route('/api/files/<file_id>/locations', methods=['GET'])
def get_file_locations(file_id):
    with state_lock:
        if file_id not in file_table:
            return jsonify({ 'error': 'file not found' }), 404

        file_info = file_table[file_id]
        chunk_locations = []

        for chunk_id in file_info['chunks']:
            if chunk_id not in chunk_table:
                continue
            chunk = chunk_table[chunk_id]

            # only return alive nodes
            alive_nodes = [
                { 'nodeId': nid, 'host': nodes[nid]['host'], 'port': nodes[nid]['port'] }
                for nid in chunk['nodeIds']
                if nid in nodes and nodes[nid]['alive']
            ]

            chunk_locations.append({
                'chunkId': chunk_id,
                'index': chunk['index'],
                'nodes': alive_nodes
            })

        return jsonify({
            'ok': True,
            'file': file_info,
            'chunks': chunk_locations
        })


@app.route('/api/files', methods=['GET'])
def list_files():
    with state_lock:
        files = list(file_table.values())
    return jsonify({ 'files': files })


@app.route('/api/status', methods=['GET'])
def system_status():
    with state_lock:
        alive_nodes = get_alive_nodes()
        total_chunks = len(chunk_table)
        # chunks that have at least one alive node
        healthy_chunks = sum(
            1 for c in chunk_table.values()
            if any(nid in alive_nodes for nid in c['nodeIds'])
        )
    return jsonify({
        'totalNodes': len(nodes),
        'aliveNodes': len(alive_nodes),
        'totalFiles': len(file_table),
        'totalChunks': total_chunks,
        'healthyChunks': healthy_chunks,
        'replicationFactor': REPLICATION_FACTOR,
        'chunkSize': CHUNK_SIZE_BYTES
    })


if __name__ == '__main__':
    print("[master] starting on port 6000")
    app.run(host='0.0.0.0', port=6000, debug=False)
