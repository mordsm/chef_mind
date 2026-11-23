// Downloads public model files only; synthesis never contacts these hosts.
import {mkdir,writeFile,rename,readFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {fileURLToPath} from 'node:url';
import path from 'node:path';

const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..','.runtime','local-speech');
const models=[
 {repo:'thewh1teagle/piper-he-noa',revision:'23f8e06909e9a1e562a50f99df63e3785451379a',files:['he_IL-noa-medium.onnx','he_IL-noa-medium.onnx.json']},
 {repo:'thewh1teagle/renikud',revision:'a59c632c8cbac0f8c63f298cad77ef3a3a2547c9',files:['model.onnx']},
];
await mkdir(root,{recursive:true});
const manifest=[];
for(const model of models){
 const metadata=await fetch(`https://huggingface.co/api/models/${model.repo}/revision/${model.revision}?blobs=true`);
 if(!metadata.ok)throw Error(`Model metadata: ${metadata.status}`);
 const info=await metadata.json();
 for(const file of model.files){
  const entry=info.siblings.find(item=>item.rfilename===file);
  if(!entry)throw Error(`Missing model file: ${file}`);
  const target=path.join(root,file);
  let data;try{data=await readFile(target);}catch{}
  if(!data||data.length!==entry.size||entry.lfs?.sha256&&createHash('sha256').update(data).digest('hex')!==entry.lfs.sha256){
   const response=await fetch(`https://huggingface.co/${model.repo}/resolve/${model.revision}/${file}`);
   if(!response.ok)throw Error(`Model download ${file}: ${response.status}`);
   data=Buffer.from(await response.arrayBuffer());
   if(data.length!==entry.size||entry.lfs?.sha256&&createHash('sha256').update(data).digest('hex')!==entry.lfs.sha256)throw Error(`Model integrity check failed: ${file}`);
   await writeFile(target+'.part',data);await rename(target+'.part',target);
  }
  const row={...model,files:undefined,file,bytes:data.length,sha256:createHash('sha256').update(data).digest('hex'),license:info.cardData?.license};
  manifest.push(row);console.log(`${file}: ${data.length} bytes, verified`);
 }
}
await writeFile(path.join(root,'manifest.json'),JSON.stringify(manifest,null,2));
console.log(`Local Hebrew voice installed: ${root}`);
