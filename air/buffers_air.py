"""Stage3D buffer validation and immutable data for Metal submission."""
import struct

class Buffers:
 def buffer_service(self,owner,name,obj,r):
  if obj==self.context and name in ('createVertexBuffer','createIndexBuffer'):
   vertex=name=='createVertexBuffer'
   count=r[1];width=r[2] if vertex else 1
   if not 0<count<=393216 or not 1<=width<=64:return 1
   q='flash.display3D.'+('VertexBuffer3D' if vertex else 'IndexBuffer3D')
   p=self._display(q)
   self.buffers[p]=(count,width,vertex,None)
   r[0]=p;return 0
  if obj not in self.buffers:return None
  if name=='dispose':
   del self.buffers[obj];r[0]=4;return 0
  if name!='uploadFromVector':return 1
  count,width,vertex,_=self.buffers[obj]
  data=self.vectors[r[1]]
  start,n=r[2],r[3]
  if start or n>count or n*width>len(data):return 1
  values=data[:n*width]
  raw=struct.pack('<'+str(len(values))+('f' if vertex else 'H'),*values)
  self.buffers[obj]=(count,width,vertex,raw)
  r[0]=4;return 0
