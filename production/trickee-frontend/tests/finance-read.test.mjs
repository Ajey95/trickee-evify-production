import assert from 'node:assert/strict';
import test from 'node:test';
import vm from 'node:vm';
import {readFileSync} from 'node:fs';
import ts from 'typescript';

test('Finance ledger reads allow a full transfer and preserve cancellation', async()=>{
  let request;
  const exports={};
  const source=ts.transpileModule(readFileSync(new URL('../lib/finance-api.ts',import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
  vm.runInNewContext(source,{exports,URLSearchParams,require:()=>({fetcher:async(path,options)=>{request={path,options};return {success:true,data:{accounts:20}};}})});
  const controller=new AbortController();
  assert.equal((await exports.financeRead('/finance/dealer',controller.signal)).accounts,20);
  assert.equal(request.options.timeoutMs,60000);
  assert.equal(request.options.signal,controller.signal);
  assert.equal(request.options.cache,'no-store');
});
