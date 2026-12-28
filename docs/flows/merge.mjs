// Render the complete flow graph after the full TLC run. No checking happens here.
import {readFileSync,writeFileSync} from "node:fs"
const snapshot=process.argv[3]==="snapshot"
const bounded=process.argv[3]==="bounded"
const recognition=process.argv[3]==="recognition"
const {state,step}=await import(recognition ? "./recognition/view.mts" : snapshot ? "./snapshot/view.mts" : bounded ? "./bounded/view.mts" : "./ask/view.mts")
const labels=[],ids=new Map(),edges=[],arrows=new Map()
for(const line of readFileSync(process.argv[2],"utf8").split("\n")){
  const edge=line.match(/^(-?\d+) -> (-?\d+) \[label="(\w+)"/)
  if(edge){edges.push(edge.slice(1));continue}
  const node=line.match(/^(-?\d+) \[label="(.+)"/)
  if(!node)continue
  if(recognition){
    const value=node[2].replaceAll('\\"','"').match(/screen \|-> "([^"]+)"/)
    if(!value)throw Error("Missing recognition screen")
    const label=state({s:{screen:value[1]}})
    if(!labels.includes(label))labels.push(label)
    ids.set(node[1],labels.indexOf(label))
    continue
  }
  const values={}
  for(const [,key,x] of node[2].matchAll(/(\w+) = (TRUE|FALSE|\d+|\[\w+ \|->)/g)){
    values[key]=x.startsWith("[")?{[x.slice(1,-4)]:{tag:"UNIT"}}:
      x==="TRUE"?true:x==="FALSE"?false:Number(x)
  }
  if(Object.keys(values).length!==(snapshot?21:bounded?20:15))throw Error("Unexpected state in TLC dump")
  const label=state(values)
  if(!labels.includes(label))labels.push(label)
  ids.set(node[1],labels.indexOf(label))
}
for(const [a,b,action] of edges){
  if(!ids.has(a)||!ids.has(b))throw Error("Unknown state")
  const key="s"+ids.get(a)+" --> s"+ids.get(b)
  if(!arrows.has(key))arrows.set(key,new Set())
  arrows.get(key).add(step(action))
}
if(!ids.size||!edges.length)throw Error("Empty graph")
const lines=["---",recognition?'title: "Before a post is saved"':snapshot?'title: "Ask Flint · As of Proceed"':bounded?'title: "Ask Flint · Bounded refresh"':'title: "Ask Flint · complete transition graph"',"---","stateDiagram-v2",
  ...labels.map((v,i)=>"  s"+i+": "+v),"  [*] --> s0",
  ...[...arrows].map(([key,actions])=>"  "+key+": "+[...actions].join(" or "))]
writeFileSync(recognition?"recognition.mmd":"full.mmd",lines.join("\n")+"\n")
console.log({states:ids.size,steps:edges.length,labels,arrows:arrows.size})
