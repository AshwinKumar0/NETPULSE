const fs=require("node:fs"), esbuild=require("esbuild");
const js=esbuild.buildSync({entryPoints:['app.tsx'],bundle:true,minify:true,write:false,jsx:'automatic',define:{'process.env.NODE_ENV':'"production"'}}).outputFiles[0].text
const font=fs.readFileSync('node_modules/@fontsource-variable/inter/files/inter-latin-wght-normal.woff2').toString('base64')
const css=fs.readFileSync('styles.css','utf8')
fs.writeFileSync('../NetPulse.html',`<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>NetPulse · Network diagnostics prototype</title><style>@font-face{font-family:Inter;src:url(data:font/woff2;base64,${font});font-weight:100 900}${css}</style></head><body><div id="root"></div><script>${js.replace(/<\/script/gi,'<\\/script')}</script></body></html>`)
