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
 const r=x.result.structuredContent??JSON.parse(x.result.content[0].text)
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
run('edit_item',{adds})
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
