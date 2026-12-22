"""Bindings for the three AGAL instruction sequences emitted by QuadBatch."""
import struct

class DrawState:
    def reset_draw(self):
        self.attributes={}
        self.draws=0
        self.sampler=None
        self.alpha=(1.,)*4
        self.projection=None
        self.active_program=None

    def bind(self,a,name,r):
        if name=='setProgramConstantsFromVector':
            if a.string(r[1])!='vertex' or r[2] or a.u(r[13])!=1:return False
            self.alpha=tuple(a.vectors[r[3]][:4])
        elif name=='setProgramConstantsFromMatrix':
            if a.string(r[1])!='vertex' or r[2]!=1:return False
            m=a.matrices3d[r[3]]
            self.projection=tuple(m if a.u(r[13]) else [m[i%4*4+i//4] for i in range(16)])
        elif name=='setTextureAt':
            if r[1]:return False
            self.sampler=r[2]
        elif name=='setVertexBufferAt':
            if r[2]:self.attributes[r[1]]=(r[2],r[3],a.string(a.u(r[13])))
            else:self.attributes.pop(r[1],None)
        elif name=='drawTriangles':
            if not self.draw(a,r[1],r[2],r[3]):return False
            self.draws+=1
        else:return False
        r[0]=4
        return True
