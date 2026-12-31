// Renders the motion layer frame by frame from the running dashboard (start it first: node storyboard/server.cjs).
// Several browsers each render a slice of the video at once (as many as memory and cores allow; --workers N to choose).
// Usage: node render_overlay.cjs [--workers N]   or   node render_overlay.cjs --stills <dir> <t1> <t2> ...
const path = require('node:path');
const fs = require('node:fs');
const os = require('node:os');
const {spawn, spawnSync} = require('node:child_process');
const edit = path.resolve(__dirname, '..');
const config = JSON.parse(fs.readFileSync(path.join(edit, 'project.json'), 'utf8'));
const puppeteer = require(path.join(config.studio, 'Tools', 'node_modules', 'puppeteer-core'));
const FPS = config.fps;

async function open() {
  const browser = await puppeteer.launch({executablePath: config.chrome, headless: true, args: ['--disable-gpu', '--force-device-scale-factor=1']});
  const page = await browser.newPage();
  page.on('pageerror', e => { console.error('page error:', e.message); process.exitCode = 1; });
  await page.setViewport({width: 1080, height: 1920, deviceScaleFactor: 1});
  await page.goto(`http://127.0.0.1:${config.port}/render.html`, {waitUntil: 'networkidle2'});
  await page.waitForFunction('window.ready === true', {timeout: 60000});
  return {browser, page};
}

// Frames [from, to) into one file. qtrle keeps the alpha channel, so the layer composites cleanly over the picture.
async function slice({browser, page}, from, to, out) {
  const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'png', '-i', '-', '-c:v', 'qtrle', '-pix_fmt', 'argb', out], {stdio: ['pipe', 'inherit', 'inherit']});
  const closed = new Promise(r => ff.on('close', r));
  for (let n = from; n < to; n++) {
    await page.evaluate(v => window.seekTo(v), n / FPS);
    const shot = await page.screenshot({omitBackground: true, type: 'png', optimizeForSpeed: true});
    if (!ff.stdin.write(shot)) await new Promise(r => ff.stdin.once('drain', r));
  }
  ff.stdin.end();
  if (await closed) throw new Error(`ffmpeg failed on ${out}`);
  await browser.close();
}

(async () => {
  const args = process.argv.slice(2);
  if (args[0] === '--stills') {
    const {browser, page} = await open();
    fs.mkdirSync(args[1], {recursive: true});
    for (const t of args.slice(2)) {
      await page.evaluate(v => window.seekTo(v), Number(t));
      await page.screenshot({path: path.join(args[1], `o-${String(t).padStart(6, '0')}.png`), omitBackground: true});
    }
    await browser.close();
    return;
  }
  const started = Date.now(), at = args.indexOf('--workers');
  const fit = Math.max(1, Math.min(4, Math.floor((os.totalmem() / 1e9 - (process.platform === 'win32' ? 5 : 4)) / 1.5), Math.floor(os.cpus().length / 2)));
  const count = at >= 0 ? Number(args[at + 1]) : fit;
  const first = await open();
  const frames = Math.round(await first.page.evaluate('window.duration') * FPS);
  const pages = [first, ...await Promise.all(Array.from({length: count - 1}, open))];
  const media = path.join(edit, 'media');
  const parts = pages.map((p, i) => ({p, from: Math.round(frames * i / count), to: Math.round(frames * (i + 1) / count), name: `overlay-${i}.mov`}));
  await Promise.all(parts.map(({p, from, to, name}) => slice(p, from, to, path.join(media, name))));
  const list = path.join(media, 'overlay-parts.txt');
  fs.writeFileSync(list, parts.map(p => `file '${p.name}'\n`).join(''));
  const join = spawnSync('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', list, '-c', 'copy', path.join(media, 'overlay.mov')], {stdio: 'inherit'});
  if (join.status) throw new Error('could not join the overlay parts');
  for (const p of parts) fs.unlinkSync(path.join(media, p.name));
  fs.unlinkSync(list);
  console.log(`media/overlay.mov: ${frames} frames in ${Math.round((Date.now() - started) / 1000)}s with ${count} browsers`);
})().catch(error => { console.error(error); process.exit(1); });
