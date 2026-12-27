// Compile surveyed world-space data to a north-up relief map. No editor or GPU capture at runtime.
import { readFileSync, writeFileSync } from 'node:fs';
import { deflateSync } from 'node:zlib';
const size=1536, len=size*size;
const folder=new URL('../../Saved/PostOffice/',import.meta.url);
function writePng(name,rgb){
    const u32=n=>{const out=Buffer.alloc(4);out.writeUInt32BE(n>>>0);return out};
    function chunk(tag,data){
        const body=Buffer.concat([Buffer.from(tag),data]);let crc=-1;
        for(const byte of body){crc^=byte;for(let j=0;j<8;j++)crc=(crc>>>1)^((crc&1)?0xedb88320:0)}
        return Buffer.concat([u32(data.length),body,u32(~crc)]);
    }
    const raw=Buffer.alloc(3*len+size);
    for(let i=0;i<size;i++)rgb.copy(raw,i*(3*size+1)+1,i*3*size,(i+1)*3*size);
    writeFileSync(new URL(name+'.png',folder),Buffer.concat([Buffer.from('89504e470d0a1a0a','hex'),
        chunk('IHDR',Buffer.concat([u32(size),u32(size),Buffer.from([8,2,0,0,0])])),
        chunk('IDAT',deflateSync(raw)),chunk('IEND',Buffer.alloc(0))]));
}
function blur(arr,r){
    const out=new Float32Array(len);
    function pass(a,b){
        for(let y=0;y<size;y++){
            let s=0;
            const i=y*size;
            for(let x=-r;x<=r;x++)s+=a[i+Math.max(0,x)];
            for(let x=0;x<size;x++){
                b[x*size+y]=s/(2*r+1);
                s+=a[i+Math.min(size-1,x+r+1)]-a[i+Math.max(0,x-r)];
            }
        }
    }
    pass(arr,out);pass(out,arr);
}
const clamp=v=>Math.min(1,Math.max(v,0));
const mix=(a,b,t)=>a+(b-a)*t;
let seed=702;
const rand=()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296);
for(let id=0;id<(process.argv.includes('--catchment')?1:4);id++){
    const name='Atlas'+id;
    const load=ext=>readFileSync(new URL(name+ext,folder));
    const {n,scale,origin,extent,trees,features,routes,sites,layers,water}=JSON.parse(load('.json'));
    if(!id&&process.argv.includes('--catchment')&&!water)throw Error('Survey the catchment before painting');
    const raw=load('.r16'),side=layers.includes('Roadside')?load('Roadside.r8'):null;
    const h=new Float32Array(len),forest=h.slice(),road=h.slice(),stone=h.slice(),roof=h.slice();
    const px=size/(2*extent);
    const out=Buffer.alloc(len*3);
    const ind=(x,y)=>Math.min(size-1,Math.max(0,x))+size*Math.min(size-1,Math.max(0,y));
    for(let y=0;y<size;y++)for(let x=0;x<size;x++){
        const i=x+y*size;
        const j=Math.round((size-y-.5)*(n-1)/size)+Math.round((x+.5)*(n-1)/size)*n;
        h[i]=(origin+(raw.readUInt16LE(2*j)-32768)*scale/128)/100;
        if(side)road[i]=side[j]/255;
    }
    function patch(field,north,east,rx,ry,value,round=false){
        const cx=size/2+east*px,cy=size/2-north*px;
        rx*=px;ry*=px;
        for(let y=Math.max(0,Math.floor(cy-ry));y<Math.min(cy+ry,size);y++)
            for(let x=Math.max(0,Math.floor(cx-rx));x<Math.min(cx+rx,size);x++){
                const v=round ? clamp((1-((x-cx)/rx)**2-((y-cy)/ry)**2)*4) : 1;
                field[x+y*size]=Math.max(field[x+y*size],v*value);
            }
    }
    for(const [x,y] of trees){
        const r=3+rand()*3.4;
        patch(forest,x,y,r,r*.91,.72+rand()*.28,true);
    }
    const canopy=forest.slice();
    blur(canopy,13);blur(canopy,11);blur(forest,1);
    for(const [kind,x,y,r,s] of features){
        if(kind.startsWith("SM_Road"))patch(road,x,y,s,r,1);
        else if(/Ridge|Cliff/.test(kind))patch(stone,x,y,s*.84,r*.84,.76,true);
        else if(id===3 && !/Plane/.test(kind))patch(roof,x,y,Math.min(s,8),Math.min(r,8),.9);
    }
    if(!id){
        for(const path of routes)for(let k=1;k<path.length;k++){
            const [x,y]=path[k-1], [xx,yy]=path[k];
            for(let j=0;j<=32;j++)patch(road,mix(x,xx,j/32),mix(y,yy,j/32),4.4,4.4,1,true);
        }
        patch(road,-7,0,4.4,10,1);
        patch(roof,-23.5,0,9.3,7,1);
        for(const code of ['US','EU']){
            const [x,y]=sites[code],sign=code==='EU'?1:-1;
            patch(road,x,y-sign*4,24,5.2,1);
            for(const dy of [-12.4,0,12.4])for(const dx of [-14.5,14.5])
                patch(roof,x+dx,y+dy,5,4.4,1);
            patch(roof,x,y+sign*25.5,6.6,4.4,1);
        }
    }
    const soundings=water?h.slice():null;
    blur(h,4);blur(h,3);blur(stone,2);blur(road,1);
    const outer=road.slice();blur(outer,4);
    for(let y=0;y<size;y++)for(let x=0;x<size;x++){
        const i=x+size*y, z=h[i];
        const diff=h[ind(x+4,y)]-h[ind(x-4,y)]+h[ind(x,y+4)]-h[ind(x,y-4)];
        const f=clamp(canopy[i]*1.65), t=clamp((z+2)/(id===1?46:10));
        let color=[mix(202,239,t),mix(195,218,t),mix(153,170,t)];
        function wash(rgb,alpha){for(let j=0;j<3;j++)color[j]=mix(color[j],rgb[j],clamp(alpha))}
        wash([112,142,107],f*.74);
        wash([64,101,83],forest[i]*(.23+.46*f));
        wash([152,114,88],stone[i]*.72);
        if(water)wash([170,107,71],clamp((z-10)/95)*.64);
        if(id===1&&z<.45)wash([84,150,159],.77);
        const interval=id===1?4:water&&z>8?8:1.04;
        const contour=1-Math.abs((z/interval+99.39)%1-.5)*2;
        if(id<2)wash([108,90,58],clamp((contour-.91)*12)*.29);
        const ns=(size/2-y)/px,we=(x-size/2)/px;
        const grid=(id===1?50:100)*px;
        if(Math.abs(x-size/2)%grid<1.6 || Math.abs(y-size/2)%grid<1.6)wash([90,82,57],.17);
        const light=water&&z>8?Math.max(-61,Math.min(48,diff*7))+13*(rand()-.5):
            Math.max(-28,Math.min(23,diff*(id===1?3:38)))+12*(rand()-.5);
        for(let j=0;j<3;j++)color[j]+=light;
        if(water){
            const [middle,width,surface]=water.stations[Math.round(we+extent)];
            const sea=we-water.coast[Math.round(ns+extent)];
            const bank=we<water.source?-500:width-Math.abs(ns-middle)-Math.max(we-348,0)*1.6;
            const island=sea>5 && we>351 && soundings[i]>water.level;
            const depth=island?-20:Math.max(sea,bank);
            const salt=clamp((we-212)/150);
            if(island){
                wash([246,225,171],.96);
                wash([63,116,68],clamp((soundings[i]-water.level-.48)*.96)*(.66+forest[i]*.32));
                wash([34,79,59],forest[i]*.44);
            }
            if(depth>-8){
                wash([255,236,190],clamp(1+depth/8)*(.44+.54*salt));
                wash([42,83,86],clamp((depth+2)*.79));
                wash([53,145,164],clamp(depth+.48));
                wash([96,192,187],clamp(depth+.5)*clamp(1-depth/26)*salt);
                wash([28,96,135],clamp(sea/135)*.93);
                if(sea>3)wash([127,211,194],clamp(1-(water.level-soundings[i])/6)*.8);
                const surf=Math.cos(.63*depth+.4*Math.sin(ns*.14)+.13*Math.sin(ns*.55));
                if(depth>0){
                    wash([228,255,242],clamp((surf-.81)*5)*clamp((34-depth)/35)*salt*.87);
                    wash([224,255,250],clamp(surface/55)*(.28+.33*rand()));
                    if(depth>36)wash([179,236,228],clamp((Math.sin(depth*.125)-.994)*155)*.25);
                    for(let j=0;j<3;j++)color[j]+=9*(rand()-.5);
                }
            }
        }
        wash([97,64,43],clamp(outer[i]*3.8));
        wash([255,246,208],clamp(road[i]*1.65));
        wash([126,61,40],roof[i]);
        if(water&&Math.abs(ns+304)<11&&Math.abs(we+4)<4)wash(Math.abs(we+4)>2.6?[72,53,40]:[216,154,90],1);
        for(let j=0;j<3;j++)out[i*3+j]=Math.min(255,Math.max(0,Math.round(color[j])));
    }
    writePng(name,out);
    console.log(name,extent,trees.length);
}
