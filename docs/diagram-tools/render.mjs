import {instance} from '@viz-js/viz';
import {Resvg} from '@resvg/resvg-js';
import {readFile, writeFile, readdir} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import path from 'node:path';
const directory = fileURLToPath(new URL('../diagrams/', import.meta.url));
const viz = await instance();
const report = [];
for (const filename of (await readdir(directory)).filter(n=>n.endsWith('.dot')).sort()) {
  const dot = await readFile(path.join(directory,filename),'utf8');
  const result = viz.render(dot, {format:'svg',engine:'dot'});
  if (result.status !== 'success' || result.errors.some(e=>e.level==='error')) throw new Error(JSON.stringify(result.errors));
  const svg = result.output;
  const base = filename.slice(0,-4);
  await writeFile(path.join(directory,base+'.svg'),svg);
  const png = new Resvg(svg, {background:'white',fitTo:{mode:'width',value:base==='relational-erd'?6400:3600},
    font:{loadSystemFonts:true,defaultFontFamily:'Arial'}}).render();
  await writeFile(path.join(directory,base+'.png'),png.asPng());
  report.push({diagram:base,width:png.width,height:png.height,warnings:result.errors});
}
await writeFile(path.join(directory,'render-verification.json'),JSON.stringify({graphviz:viz.graphvizVersion,diagrams:report},null,2)+'\n');
console.log(JSON.stringify(report,null,2));
