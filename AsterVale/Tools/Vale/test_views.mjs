// Optional Node smoke tests for the two local, generated review pages.
// Execute only the in-repository template scripts against the exported JSON.
import { readFileSync, existsSync } from 'node:fs';
import { strict as assert } from 'node:assert';
import { createContext, runInContext } from 'node:vm';
import { fileURLToPath } from 'node:url';
import { dirname, join, resolve } from 'node:path';
import { createHash } from 'node:crypto';

const here = dirname(fileURLToPath(import.meta.url));
const root = join(here, '../../Saved/Vale');
class Node {
    children = [];
    value = '';
    textContent = '';
    style = {setProperty: (k,v) => {this.style[k] = v;}};
    replaceChildren() { this.children = []; }
    appendChild(n) { this.children.push(n); }
    append(...items) { this.children.push(...items); }
    setAttribute(k,v) { this[k] = v; }
    querySelector(s) { return this.children.find(n => '.' + n.className === s); }
    scrollIntoView() {}
    focus() {}
}
function page(file, dir, filename) {
    const template = readFileSync(join(here,file),'utf8');
    const built = readFileSync(join(root,dir,filename),'utf8');
    const elements = new Map([...template.matchAll(/\bid="([^"]+)"/g)].map(([,id])=>[id,new Node()]));
    const get = id=>{ assert(elements.has(id), 'Missing '+id); return elements.get(id); };
    const window = {addEventListener() {}};
    const location = {hash:''};
    const ctx = createContext({document: { getElementById:get, createElement:()=>new Node() },
        window, location, assert, console, checkFile:(ref,sha)=>{
            const path = resolve(root,dir,decodeURI(ref));
            assert(existsSync(path),path);
            assert.equal(createHash('sha256').update(readFileSync(path)).digest('hex'),sha);
        }});
    const body = template.split('<script>').pop().split('</script>')[0];
    const index = built.match(/id="data">([\s\S]*?)<\/script>/);
    if(index) get('data').textContent=index[1];
    if(body.includes('/*PHOTOGRAPHS*/')){
        const raw = readFileSync(join(root,dir,'Album.json'),'utf8').replaceAll('<','\\u003c');
        const unix = text=>text.replaceAll('\r\n','\n');
        assert(unix(template.replace('/*PHOTOGRAPHS*/',()=>raw))===unix(built),'Regenerate the gallery');
        ctx.photographs = JSON.parse(raw);
    }
    runInContext(body.replace('/*PHOTOGRAPHS*/','photographs'),ctx,{filename});
    return code=>runInContext(code,ctx,{filename,timeout:12000});
}
const shots = page('album.html','Walkthrough','index.html');
shots(
    'assert(entries.length>=4); for(const [i,n] of entries.entries()){'+
    'location.hash="#"+n.id; window.onhashchange(); assert.equal(current,i);'+
    'assert.equal($("select").value,n.id); assert.equal($("files").children.length,n.images.length);'+
    'assert.equal($("base").src,n.images[0].src); for(const f of n.images) checkFile(f.src,f.sha256);'+
    'assert.equal($("recording").hidden,!n.audio); if(n.audio){ checkFile(n.audio.src,n.audio.sha256);'+
    'assert.equal($("recording").children[0].src,n.audio.src); }'+
    'if(n.images.length===2){ assert.equal($("top").src,n.images[1].src); $("slide").value=17; $("slide").oninput();'+
    'assert.equal($("stage").style["--at"],"17%"); assert($("left").hidden); assert(!$("right").hidden); }}'+
    'console.log(entries.length,"views verified");');
const library = page('library.html','Library','Library.html');
library(
    'assert(hits.length>100); $("next").onclick(); assert.equal(start,50); $("prev").onclick();'+
    'assert.equal(start,0); $("kind").value="System"; $("kind").onchange(); assert.equal(hits.length,guides.length);'+
    '$("query").value="___no_such_item___"; $("query").oninput(); assert(!hits.length); $("reset").onclick();'+
    '$("query").value="vale"; $("query").oninput(); assert(hits.length>1);'+
    'const target=keys.find(k=>k.endsWith("/L_AsterVale")); assert(target); location.hash="#"+encodeURIComponent(target);'+
    'window.onhashchange(); assert.equal(active,target); assert($("detail").children.length>6);'+
    'for (const name of guides) go(name); console.log(keys.length,"catalogue rows,",guides.length,"guides verified");');
