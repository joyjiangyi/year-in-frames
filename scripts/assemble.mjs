import fs from 'node:fs'
import path from 'node:path'
import {execFileSync} from 'node:child_process'
const [manifest,output,mode]=process.argv.slice(2)
const load=p=>JSON.parse(fs.readFileSync(p,'utf8'))
const {slots,...settings}=load(new URL('timeline.json',import.meta.url))
const files=load(manifest)
function call(name,args){
 const x=JSON.parse(execFileSync(process.env.CHATCUT_BIN||'npx',[...(process.env.CHATCUT_BIN?[]:['--yes','@chatcut/cli@0.1.3']),'tools','call',name,'--args-file','-','--json'],{input:JSON.stringify(args),encoding:'utf8',maxBuffer:16000000}))
 if(!x.ok||x.result?.isError)throw Error(JSON.stringify(x))
 if(x.result.structuredContent!=null)return x.result.structuredContent
 const msg=x.result.content[0].text
 if(name==='preview_timeline')return msg
 const r=JSON.parse(msg)
 return r
}
const inputs=slots.map(({slot,...item})=>{
 const filePath=path.resolve(path.dirname(manifest),files[slot])
 if(!fs.statSync(filePath).isFile())throw Error(slot)
 return {filePath,item}
})
if(mode!=='--render'){console.log('文件核对完成',inputs.length);process.exit(0)}
if(!output||fs.existsSync(output))throw Error('请指定新的输出文件')
const {projectId,timelineId}=call('create_project',{name:path.parse(output).name,openWindow:false})
if(!projectId||!timelineId)throw Error("创建工程失败");console.log(JSON.stringify({projectId,timelineId}))
const run=(n,a)=>call(n,{projectId,...a})
run('manage_timelines',{action:'update',timelineId,...settings})
run('edit_track',{action:'create',type:'video',count:2})
run('edit_track',{action:'create',type:'audio'})
const adds=inputs.map(({filePath,item})=>{
 const {results}=run('push_asset',{filePath,skipTranscription:true})
 if(!results?.[0]?.assetId)throw Error(filePath)
 return {...item,assetId:results[0].assetId}
})
const batch=run('edit_item',{adds})
const lookFile=path.join(path.dirname(manifest),'look.json')
if(fs.existsSync(lookFile)){
 const {tone,beauty,shots}=load(lookFile)
 const grades={
  original:null,
  clear:[{exposure:.13,shadows:.11,highlights:-.15,clarity:.035},{richness:.06,subtractiveSat:1.03,hslEnabled:true,hslSaturationBlue:8,hslSaturationAqua:5}],
  warm:[{exposure:.08,shadows:.08,highlights:-.12},{temperature:6880,richness:.05,skinBias:-.08}],
  cool:[{shadows:.06,highlights:-.08},{temperature:6180,hslEnabled:true,hslSaturationBlue:6,hslLuminanceOrange:4}]
 }
 if(!Object.hasOwn(grades,tone))throw Error('未知色调')
 const updates=[],review=[]
 for(let i=0;i<slots.length;i++){
  const {slot,startFrame,durationFrames}=slots[i]
  if(slot==='titles'||slot==='audio')continue
  let face=beauty!=='off'&&shots[slot]
  if(!grades[tone]&&!face)continue
  const added=batch.adds?.[i]
  const id=added?.id??added?.itemId
  if(!id||added.assetId&&added.assetId!==adds[i].assetId)throw Error('无法核对镜头 '+slot+'，请检查已创建的工程')
  if(face?.source==='close'){
   const report=run('inspect_item',{itemId:id,module:'beauty',people:true})
   const analysis=report.appearanceAnalysis??report.value?.appearanceAnalysis
   const entry=Array.isArray(analysis)?analysis[0]:analysis
   if(entry?.people?.length!==1||entry?.frame?.faces?.length!==1){
    console.log('跳过未确认单人的镜头',slot)
    delete shots[slot]
    face=null
    if(!grades[tone])continue
   }
  }
  const patch={id}
  if(grades[tone]){
   const [primary,look]=grades[tone]
   patch.color={corrections:[{id:'primary',coreLook:'neutral',name:'曝光与层次',...primary},{name:'色调 · '+tone,coreLook:'neutral',...look}]}
  }
  if(face){
   const light=face.brightness
   patch.beauty={enabled:true,values:{'磨皮':17,'匀肤':21,'美白':light<98?18:light>165?3:10,'祛黑眼圈':12,'亮眼':6}}
   review.push(startFrame+Math.floor(durationFrames/2))
  }
  updates.push(patch)
 }
 if(updates.length){
  const changed=run('edit_item',{updates})
  if(changed.updates?.length!==updates.length)throw Error('处理数量不一致，请复核工程')
  console.log('已应用色调和美颜偏好',tone,review.length)
 }
 fs.writeFileSync(lookFile,JSON.stringify({tone,beauty,shots},null,2))
 for(let j=0;j<review.length;j+=6){
  const data=run('preview_timeline',{views:['viewer'],viewerFrames:review.slice(j,j+6)})
  console.log('近景核对',JSON.stringify(data).slice(-650))
 }
}

const v=run('validate_project',{})
if(v.status!=='valid'||v.incomplete)throw Error(JSON.stringify(v))
const {taskId}=run('export',{format:'video',timelineId,outputPath:path.resolve(output),fps:settings.fps,resolution:'1080p'})
if(!taskId)throw Error('未收到导出任务 ID')
console.log({taskId})
for(let i=0;i<40;i++){
 const r=run('track_progress',{target:'export',action:'wait',exportTaskIds:[taskId]})
 if(!r.terminal)continue
 const e=r.entries.find(e=>e.id===taskId)
 if(!e?.ok||!fs.statSync(e.outputPath).size)throw Error(JSON.stringify(r))
 console.log(e.outputPath);process.exit(0)
}
throw Error('导出未结束，按任务 ID 继续查询')
