"""
client.py - command line client for the distributed file system

usage:
  python client.py upload myfile.txt
  python client.py download <fileId> output.txt
  python client.py list
  python client.py status
"""

import sys
import math
import requests

MASTER = 'http://localhost:6000'
CHUNK_SIZE = 512  # should match master config


def upload_file(filepath):
    with open(filepath, 'rb') as f:
        file_data = f.read()

    filename = filepath.split('/')[-1].split('\\')[-1]
    file_size = len(file_data)

    print(f"uploading: {filename} ({file_size} bytes)")

    # step 1 - ask master to plan the upload
    resp = requests.post(f"{MASTER}/api/files/prepare-upload", json={
        'filename': filename,
        'fileSize': file_size
    })

    if not resp.ok:
        print(f"upload failed: {resp.json().get('error')}")
        return

    plan = resp.json()
    file_id = plan['fileId']
    assignments = plan['assignments']

    print(f"file id: {file_id}")
    print(f"splitting into {plan['numChunks']} chunks, replication factor: 3")

    # step 2 - upload each chunk to its assigned nodes
    for assignment in assignments:
        chunk_id = assignment['chunkId']
        idx = assignment['index']

        start = idx * CHUNK_SIZE
        end = min(start + CHUNK_SIZE, file_size)
        chunk_data = file_data[start:end]

        uploaded_to = []
        for node in assignment['nodes']:
            node_url = f"http://{node['host']}:{node['port']}"
            try:
                r = requests.post(
                    f"{node_url}/api/chunks/{chunk_id}",
                    data=chunk_data,
                    headers={'Content-Type': 'application/octet-stream'},
                    timeout=5
                )
                if r.ok:
                    uploaded_to.append(node['nodeId'])
            except Exception as e:
                print(f"  warning: failed to write to {node['nodeId']}: {e}")

        print(f"  chunk {idx}: stored on {uploaded_to}")

    print(f"upload complete. file id: {file_id}")
    return file_id


def download_file(file_id, output_path):
    print(f"downloading file {file_id}...")

    # ask master where the chunks are
    resp = requests.get(f"{MASTER}/api/files/{file_id}/locations")
    if not resp.ok:
        print(f"download failed: {resp.json().get('error')}")
        return

    data = resp.json()
    file_info = data['file']
    chunks = sorted(data['chunks'], key=lambda c: c['index'])

    print(f"file: {file_info['name']} ({file_info['size']} bytes)")
    print(f"chunks: {len(chunks)}")

    assembled = []

    for chunk in chunks:
        chunk_id = chunk['chunkId']
        chunk_data = None

        # try each node that has this chunk - if one is down, try the next
        for node in chunk['nodes']:
            node_url = f"http://{node['host']}:{node['port']}"
            try:
                r = requests.get(
                    f"{node_url}/api/chunks/{chunk_id}",
                    timeout=5
                )
                if r.ok:
                    chunk_data = r.content
                    print(f"  chunk {chunk['index']}: read from {node['nodeId']}")
                    break
                    # if this node failed we automatically try the next one
            except Exception as e:
                print(f"  node {node['nodeId']} unreachable, trying next... ({e})")
                continue

        if chunk_data is None:
            print(f"  ERROR: chunk {chunk['index']} is unavailable on all nodes")
            return

        assembled.append(chunk_data)

    # put it all back together
    full_data = b''.join(assembled)
    with open(output_path, 'wb') as f:
        f.write(full_data)

    print(f"download complete -> {output_path} ({len(full_data)} bytes)")


def list_files():
    resp = requests.get(f"{MASTER}/api/files")
    files = resp.json().get('files', [])
    if not files:
        print("no files stored yet")
        return
    print(f"{'ID':<15} {'Name':<30} {'Size'}")
    print("-" * 55)
    for f in files:
        print(f"{f['fileId']:<15} {f['name']:<30} {f['size']} bytes")


def show_status():
    resp = requests.get(f"{MASTER}/api/status")
    s = resp.json()
    print(f"nodes:        {s['aliveNodes']}/{s['totalNodes']} alive")
    print(f"files:        {s['totalFiles']}")
    print(f"chunks:       {s['healthyChunks']}/{s['totalChunks']} healthy")
    print(f"replication:  {s['replicationFactor']}x")
    print(f"chunk size:   {s['chunkSize']} bytes")

    # also show individual node status
    nodes_resp = requests.get(f"{MASTER}/api/nodes")
    for node in nodes_resp.json().get('nodes', []):
        status = "UP  ✓" if node['alive'] else "DOWN ✗"
        print(f"  {node['nodeId']}: {status} ({node['host']}:{node['port']})")


if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("usage: python client.py [upload|download|list|status] [args]")
        sys.exit(1)

    cmd = sys.argv[1]

    if cmd == 'upload' and len(sys.argv) >= 3:
        upload_file(sys.argv[2])
    elif cmd == 'download' and len(sys.argv) >= 4:
        download_file(sys.argv[2], sys.argv[3])
    elif cmd == 'list':
        list_files()
    elif cmd == 'status':
        show_status()
    else:
        print("usage: python client.py [upload|download|list|status] [args]")
