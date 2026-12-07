import json,cv2,sys
im=cv2.imread(sys.argv[1]+'.jpg');g=json.load(open(sys.argv[1]+'.json'))
for s in g['staves']:
  for col in s['pts']:
    for p in col: cv2.circle(im,(int(p[0]),int(p[1])),2,(255,0,0),-1)
for n in g['notes']: cv2.circle(im,(int(n['x']),int(n['y'])),5,(0,0,255),1); cv2.putText(im,str(n['p']),(int(n['x'])-5,int(n['y'])+20),0,0.4,(0,0,255),1)
for n in g['rests']: cv2.rectangle(im,(int(n['x'])-5,int(n['y'])-5),(int(n['x'])+5,int(n['y'])+5),(0,160,0),1)
for n in g['bars']: cv2.line(im,(int(n['x']),int(n['y'])-30),(int(n['x']),int(n['y'])+30),(0,200,200),1)
for n in g['accs']+g['keys']: cv2.circle(im,(int(n['x']),int(n['y'])),4,(255,0,255),-1)
for n in g['tsigs']: cv2.putText(im,'T%d'%n['c'],(int(n['x']),int(n['y'])),0,0.6,(255,100,0),2)
cv2.imwrite(sys.argv[2],im)
