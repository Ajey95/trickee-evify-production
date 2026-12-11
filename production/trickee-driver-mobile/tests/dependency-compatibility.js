// These are actual build-tool consumers, kept outside Jest's RN transforms.
const assert = require('node:assert/strict');
const {Buffer} = require('node:buffer');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {createRequire} = require('node:module');
const android = require('@react-native-community/cli-platform-android');
const ios = require('@react-native-community/cli-platform-ios');
const metro = require('metro/src/Assets');
const png = Buffer.from(
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+a/rsAAAAASUVORK5CYII=',
  'base64',
);
(async () => {
  const project = android.projectConfig(process.cwd(), {});
  assert.equal(project.packageName, 'com.trickeeandroid');
  assert.ok(project.sourceDir.endsWith('android'));
  assert.equal(ios.projectConfig(process.cwd(), {}), null);
  for (const name of ['android', 'ios']) {
    const scoped = createRequire(
      require.resolve('@react-native-community/cli-platform-' + name),
    );
    const {XMLParser, XMLValidator} = scoped('fast-xml-parser');
    const manifest = fs.readFileSync(
      'android/app/src/main/AndroidManifest.xml',
      'utf8',
    );
    assert.equal(XMLValidator.validate(manifest), true);
    assert.equal(
      new XMLParser({ignoreAttributes: false}).parse(
        '<root><value>1</value><value>2</value></root>',
      ).root.value.length,
      2,
    );
    assert.notEqual(XMLValidator.validate('<root>'), true);
  }
  assert.deepEqual(metro.getAssetSize('png', png, 'in-memory.png'), {
    width: 1,
    height: 1,
  });
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'trickee-ui-asset-'));
  const file = path.join(dir, 'pixel.png');
  fs.writeFileSync(file, png);
  try {
    const asset = await metro.getAssetData(
      file,
      'pixel.png',
      [],
      null,
      '/assets',
    );
    assert.equal(asset.width, 1);
    assert.equal(asset.height, 1);
  } finally {
    fs.unlinkSync(file);
    fs.rmdirSync(dir);
  }
  console.log(
    'Android manifest/autolink, iOS discovery, scoped XML and Metro bytes/files passed.',
  );
})().catch(e => {
  console.error(e);
  process.exitCode = 1;
});
