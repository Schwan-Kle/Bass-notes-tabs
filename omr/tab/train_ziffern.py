import sys,json,base64,numpy as np,torch,torch.nn as nn,torch.nn.functional as F
torch.manual_seed(0);torch.set_num_threads(2)
class Q(torch.autograd.Function):
    @staticmethod
    def forward(ctx,w):
        s=w.abs().max()/127+1e-12;return torch.round(w/s).clamp(-127,127)*s
    @staticmethod
    def backward(ctx,g):return g
class Net(nn.Module):
    def __init__(s):
        super().__init__();s.c1=nn.Conv2d(1,8,3,padding=1);s.c2=nn.Conv2d(8,16,3,padding=1);s.f1=nn.Linear(256,32);s.f2=nn.Linear(32,11);s.q=False
    def layers(s):return [s.c1,s.c2,s.f1,s.f2]
    def w(s,l):return Q.apply(l.weight) if s.q else l.weight
    def forward(s,x):
        x=F.relu(F.max_pool2d(F.conv2d(x,s.w(s.c1),s.c1.bias,padding=1),2))
        x=F.relu(F.max_pool2d(F.conv2d(x,s.w(s.c2),s.c2.bias,padding=1),2))
        x=F.relu(F.linear(x.flatten(1),s.w(s.f1),s.f1.bias));return F.linear(x,s.w(s.f2),s.f2.bias)
def export(net):
    q,s,b,sh=[],[],[],[]
    for l in net.layers():
        w=l.weight.detach().numpy().astype(np.float64);sc=np.abs(w).max()/127
        q.append(np.clip(np.round(w/sc),-127,127).astype(np.int8).reshape(-1));s.append(float("%.6g"%sc))
        b.append([float("%.5g"%v) for v in l.bias.detach().numpy()])
        sh.append([w.shape[0],w.shape[1],9] if w.ndim==4 else [w.shape[0],w.shape[1],1])
    return {"sh":sh,"s":s,"b":b,"w":base64.b64encode(np.concatenate(q).tobytes()).decode()}
def load(fs):
    X=[];Y=[];Wt=[]
    for f in fs.split(","):
        f,_,wt=f.partition("*");d=np.load(f);X.append(d['X']);Y.append(d['y']);Wt.append(np.full(len(d['y']),float(wt or 1)))
    return torch.tensor(np.concatenate(X)/255.,dtype=torch.float32)[:,None],torch.tensor(np.concatenate(Y)),torch.tensor(np.concatenate(Wt),dtype=torch.float32)
if __name__=="__main__":
    tr,va,out=sys.argv[1],sys.argv[2],sys.argv[3];ep=int(sys.argv[4]) if len(sys.argv)>4 else 12;init=sys.argv[5] if len(sys.argv)>5 else None
    X,Y,Wt=load(tr);Xv,Yv,_=load(va);net=Net()
    if init:net.load_state_dict(torch.load(init))
    opt=torch.optim.Adam(net.parameters(),lr=2e-3 if not init else 5e-4)
    for e in range(ep):
        net.q=e>=ep-3;net.train();p=torch.randperm(len(X))
        for i in range(0,len(X),256):
            j=p[i:i+256];x=X[j]
            # leichte Verschiebung als Augmentierung
            if True:
                dx,dy=np.random.randint(-1,2,2);x=torch.roll(x,(int(dy),int(dx)),(2,3))
            l=(F.cross_entropy(net(x),Y[j],reduction='none')*Wt[j]).mean();opt.zero_grad();l.backward();opt.step()
        net.eval()
        with torch.no_grad():pv=net(Xv).argmax(1)
        print(e,"val",(pv==Yv).float().mean().item(),flush=True)
    torch.save(net.state_dict(),out+".pt");json.dump(export(net),open(out+".json","w"))
