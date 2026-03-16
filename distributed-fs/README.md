# distributed-fs

A distributed file system inspired by Google File System (GFS). Files are split into chunks and stored across multiple nodes with automatic replication — so if a node goes down, your data is still safe.

Built this to understand how cloud storage actually works under the hood. Same fundamental concepts behind Google Drive, AWS S3, and Dropbox.

## How it works

```
Client
  │
  ├─→ Master Node (port 6000)
  │     - tracks which nodes are alive (heartbeats)
  │     - knows where every chunk lives
  │     - plans uploads and reads
  │
  ├─→ Node 1 (port 7001) ─┐
  ├─→ Node 2 (port 7002) ──┤ store actual chunk data
  └─→ Node 3 (port 7003) ─┘
```

**Upload flow:**
1. Client asks master to plan the upload
2. Master splits file into 512-byte chunks, assigns each chunk to 3 nodes
3. Client uploads each chunk to its 3 assigned nodes directly
4. If a node is down during upload, chunk goes to available nodes

**Download flow:**
1. Client asks master for chunk locations
2. Master returns alive nodes for each chunk
3. Client reads each chunk from first available node
4. If that node is down, automatically tries the next one
5. Reassembles chunks in order → original file

**Fault tolerance:**
- Each chunk stored on 3 nodes (replication factor = 3)
- Master runs heartbeat monitor every 2 seconds
- If no heartbeat for 8 seconds → node marked as dead
- System can survive 2 node failures without losing data

## Running it

### Quick start (Windows)
```
pip install -r requirements.txt
start.bat
```

### Quick start (Mac/Linux)
```
pip install -r requirements.txt
chmod +x start.sh
./start.sh
```

### Manual start (4 terminals)

```bash
# terminal 1 - master
python master/master.py

# terminal 2 - node 1
python node/node.py --port 7001 --node-id node1

# terminal 3 - node 2
python node/node.py --port 7002 --node-id node2

# terminal 4 - node 3
python node/node.py --port 7003 --node-id node3
```

### Using the client

```bash
# check cluster status
python client/client.py status

# upload a file
python client/client.py upload README.md

# list all stored files
python client/client.py list

# download a file (use the fileId from list command)
python client/client.py download abc123def456 downloaded.md
```

### Simulating node failure

```bash
# 1. upload a file
python client/client.py upload somefile.txt

# 2. kill node2 (close that terminal or Ctrl+C)

# 3. check status - node2 shows as OFFLINE after ~8 seconds
python client/client.py status

# 4. download the file - still works because chunks are on node1 and node3
python client/client.py download <fileId> recovered.txt
```

### Web dashboard

The `shared/Dashboard.jsx` component shows a live view of the cluster — node health, files, chunk stats. Plug it into any React app pointing at `localhost:6000`.

## Project structure

```
distributed-fs/
├── master/
│   └── master.py       # master node - chunk map, node registry, heartbeat monitor
├── node/
│   └── node.py         # storage node - stores chunks, sends heartbeats
├── client/
│   └── client.py       # cli client - upload, download, list, status
├── shared/
│   └── Dashboard.jsx   # react dashboard for visualizing the cluster
├── requirements.txt
├── start.sh            # starts full cluster (mac/linux)
└── start.bat           # starts full cluster (windows)
```

## API reference

### Master (port 6000)

```
POST /api/nodes/register          register a storage node
POST /api/nodes/heartbeat         node heartbeat ping
GET  /api/nodes                   list all nodes and status
POST /api/files/prepare-upload    plan a file upload (returns chunk assignments)
GET  /api/files/:fileId/locations get chunk locations for download
GET  /api/files                   list all stored files
GET  /api/status                  cluster health summary
```

### Storage Node (port 7001-7003)

```
POST /api/chunks/:chunkId         store a chunk
GET  /api/chunks/:chunkId         retrieve a chunk
DELETE /api/chunks/:chunkId       delete a chunk
GET  /api/chunks                  list stored chunks
GET  /api/health                  node health check
```

## Notes

- Chunk data stored in memory (dict) — survives as long as the process runs
- For production: write chunks to disk, persist master state to a database
- In a real GFS implementation the master would also handle re-replication automatically when it detects a node is down — here re-replication is manual for simplicity
- The 512-byte chunk size is tiny (for easy demo). Real GFS uses 64MB chunks.
