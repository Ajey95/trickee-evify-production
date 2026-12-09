import { readFileSync } from 'node:fs';
import vm from 'node:vm';
import ts from 'typescript';

export function supervisorModuleLoader(globals = {}, external = {}) {
  const modules = new Map();
  function load(file) {
    if (modules.has(file.href)) return modules.get(file.href);
    const exports = {};
    modules.set(file.href, exports);
    const source = ts.transpileModule(readFileSync(file, 'utf8'), {
      fileName: file.pathname,
      compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
    }).outputText;
    vm.runInNewContext(source, {
      console, Number, Math, Date, performance, setTimeout, clearTimeout, ...globals, exports,
      require: specifier => {
        if (external[specifier]) return external[specifier];
        if (specifier === '@trickee/driver-product/supervisor-core')
          return load(new URL('../product/supervisor-core.ts', import.meta.url));
        if (specifier.startsWith('.'))
          return load(new URL(specifier.endsWith('.ts') ? specifier : specifier + '.ts', file));
        throw new Error(`Unexpected supervision dependency: ${specifier}`);
      },
    });
    return exports;
  }
  return load;
}
