const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const source = fs.readFileSync('language.js','utf8');
const tags = Object.keys(JSON.parse(fs.readFileSync('_tools/ui.json')));
function run(languages, saved, root='./') {
  let target, change;
  const select = {options: tags.map(value=>({value})), addEventListener:(_, f)=>change=f};
  vm.runInNewContext(source, {
    navigator:{languages}, window:{addEventListener(){}},
    document:{querySelector:()=>select,documentElement:{dataset:{root}}},
    location:{hash:'#apps',search:'?a',replace:url=>target=url,assign:url=>target=url},
    localStorage:{getItem:()=>saved,setItem:(_,value)=>saved=value}
  });
  const initial = target;
  select.value='uk';
  change();
  assert.equal(saved,'uk');
  assert.equal(target,root+'uk/index.html?a#apps');
  return initial;
}
for (const lang of tags) assert.equal(run([lang]),lang==='en'?undefined:'./'+lang+'/index.html?a#apps');
assert.equal(run(['zz','zh-TW']),'./zh-Hant/index.html?a#apps');
assert.equal(run(['zh-Hans-HK']),'./zh-Hans/index.html?a#apps');
assert.equal(run(['in-ID']),'./id/index.html?a#apps');
assert.equal(run(['ja'],'ru'),'./ru/index.html?a#apps');
assert.equal(run(['ja'],'en'),undefined);
assert.equal(run(['zz'],'invalid'),undefined);
assert.equal(run(['ja'],'ru','../'),undefined);
console.log('20 locales, manual override, links and fallback PASS');
