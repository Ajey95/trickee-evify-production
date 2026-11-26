const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const ts=require('typescript');
const path=require('node:path');
process.env.TZ='Asia/Kolkata';
test('UTC trip completion round-trips through datetime-local without shifting earnings',()=>{
  const source=fs.readFileSync(path.join(__dirname,'../lib/finance-time.ts'),'utf8');
  const output=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.CommonJS}}).outputText;
  const api={};new Function('exports',output)(api);
  const instant='2026-11-26T00:30:00.000Z';
  const value=api.localDateTimeValue(instant);
  assert.equal(value,'2026-11-26T06:00');
  assert.equal(new Date(value).toISOString(),instant);
});
