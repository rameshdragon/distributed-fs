@echo off
echo Starting distributed file system...
echo.

echo [1/4] Starting master node on port 6000...
start "master" python master/master.py
timeout /t 2 /nobreak > nul

echo [2/4] Starting node1 on port 7001...
start "node1" python node/node.py --port 7001 --node-id node1

echo [3/4] Starting node2 on port 7002...
start "node2" python node/node.py --port 7002 --node-id node2

echo [4/4] Starting node3 on port 7003...
start "node3" python node/node.py --port 7003 --node-id node3

echo.
echo Cluster is up!
echo   master:  http://localhost:6000
echo   node1:   http://localhost:7001
echo   node2:   http://localhost:7002
echo   node3:   http://localhost:7003
echo.
echo To upload:   python client/client.py upload yourfile.txt
echo To list:     python client/client.py list
echo To status:   python client/client.py status
echo.
pause
