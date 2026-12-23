cd /tmp/tools
(node figura.mjs ada /tmp/work/d7 /tmp/work/nd.glb /tmp/work/ossa-donna.json && node pack.mjs /tmp/work/nd.glb /tmp/work/tex /tmp/work/out/donna.glb 1024) > /tmp/s/fa.log 2>&1 &
(node figura.mjs bruce /tmp/work/u7 /tmp/work/nu.glb /tmp/work/ossa-uomo.json && node pack.mjs /tmp/work/nu.glb /tmp/work/tex /tmp/work/out/uomo.glb 1024) > /tmp/s/fb.log 2>&1 &
wait; tail -qn 1 /tmp/s/fa.log; tail -qn 1 /tmp/s/fb.log; cp /tmp/work/out/{donna,uomo}.glb /home/user/lightsimulator/public/human/mh/
