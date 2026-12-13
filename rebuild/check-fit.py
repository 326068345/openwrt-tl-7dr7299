import hashlib,struct,sys,zlib
from pathlib import Path
for arg in sys.argv[1:]:
 data=Path(arg).read_bytes()
 magic,size,pos,strings=struct.unpack_from('>4I',data)
 assert magic==0xd00dfeed
 stack=[];props={}
 while True:
  token,=struct.unpack_from('>I',data,pos);pos+=4
  if token==1:
   end=data.index(0,pos);stack.append(data[pos:end].decode());pos=(end+4)&~3
  elif token==2:stack.pop()
  elif token==3:
   length,k=struct.unpack_from('>II',data,pos);pos+=8
   key=data[strings+k:data.index(0,strings+k)].decode()
   props.setdefault('/'.join(stack),{})[key]=data[pos:pos+length];pos=(pos+length+3)&~3
  elif token==9:break
  else:assert token==4
 images=[p for p in props if p.startswith('/images/') and p.count('/')==2]
 assert images
 for image in images:
  val=props[image]
  if 'data' in val: blob=val['data']
  else:
   offset=int.from_bytes(val['data-position'],'big') if 'data-position' in val else ((size+3)&~3)+int.from_bytes(val['data-offset'],'big')
   length=int.from_bytes(val['data-size'],'big'); blob=data[offset:offset+length]; assert len(blob)==length
  hashes=[v for k,v in props.items() if k.startswith(image+'/hash') and 'algo' in v];assert hashes
  for v in hashes:
   algo=v['algo'].rstrip(bytes(1)).decode()
   digest=zlib.crc32(blob).to_bytes(4,'big') if algo=='crc32' else hashlib.new(algo,blob).digest()
   assert digest==v['value'],(arg,image,algo)
 print(Path(arg).name,', '.join(images))
