#!/bin/bash
# starts the full cluster: 1 master + 3 storage nodes
# run this from the root of the project

echo "starting distributed file system..."
echo ""

# start master
echo "[1/4] starting master node on port 6000..."
python master/master.py &
MASTER_PID=$!
sleep 1

# start 3 storage nodes
echo "[2/4] starting node1 on port 7001..."
python node/node.py --port 7001 --node-id node1 &
NODE1_PID=$!

echo "[3/4] starting node2 on port 7002..."
python node/node.py --port 7002 --node-id node2 &
NODE2_PID=$!

echo "[4/4] starting node3 on port 7003..."
python node/node.py --port 7003 --node-id node3 &
NODE3_PID=$!

echo ""
echo "cluster is up!"
echo "  master:  http://localhost:6000"
echo "  node1:   http://localhost:7001"
echo "  node2:   http://localhost:7002"
echo "  node3:   http://localhost:7003"
echo ""
echo "to upload a file:    python client/client.py upload yourfile.txt"
echo "to list files:       python client/client.py list"
echo "to check status:     python client/client.py status"
echo "to download a file:  python client/client.py download <fileId> output.txt"
echo ""
echo "press Ctrl+C to stop everything"

# wait and cleanup on exit
trap "kill $MASTER_PID $NODE1_PID $NODE2_PID $NODE3_PID 2>/dev/null" EXIT
wait
