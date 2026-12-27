const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');

(async () => {
    global.document = {querySelectorAll: () => []};
    const source = fs.readFileSync(path.join(__dirname, '../static/js/affiliates.js'), 'utf8');
    const {copyPublicValue} = await import('data:text/javascript;base64,' + Buffer.from(source).toString('base64'));
    let copied;
    const url = 'https://app.aquaperps.com/u/oessystems01';
    const link = {getAttribute: key => key === 'href' ? url : null};
    assert.equal(await copyPublicValue(link, {writeText: async value => {copied = value;}}), true);
    assert.equal(copied, url);
    assert.equal(await copyPublicValue(link, {writeText: async () => {throw new Error('denied');}}), false);
    assert.equal(await copyPublicValue(null, {}), false);
    console.log('PASS direct provider clipboard behavior');
})().catch(error => {console.error(error); process.exitCode=1;});
