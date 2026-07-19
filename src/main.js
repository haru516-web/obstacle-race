import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import './style.css';

const canvas = document.querySelector('#game');
const app = document.querySelector('#app');
const startScreen = document.querySelector('#startScreen');
const resultScreen = document.querySelector('#resultScreen');
const pauseScreen = document.querySelector('#pauseScreen');
const meterFill = document.querySelector('#meterFill');
const muuLabel = document.querySelector('#muuLabel');
const missionCount = document.querySelector('#missionCount');
const comboLabel = document.querySelector('#comboLabel');
const comboCount = document.querySelector('#comboCount');
const speech = document.querySelector('#speech');
const speechText = document.querySelector('#speechText');
const placementHint = document.querySelector('#placementHint');
const toast = document.querySelector('#toast');
const liveScore = document.querySelector('#liveScore');
const reactionPanel = document.querySelector('#reactionPanel');
const reactionName = document.querySelector('#reactionName');
const boopButton = document.querySelector('#boopButton');
const boopRemain = document.querySelector('#boopRemain');
const worldClock = document.querySelector('.world-clock');
const worldTimeLabel = document.querySelector('#worldTime');
const dayLabel = document.querySelector('#dayLabel');
const moodTierEls = [...document.querySelectorAll('[data-mood-tier]')];
const destinationName = document.querySelector('#destinationName');
const destinationDistance = document.querySelector('#destinationDistance');
const directTouchHint = document.querySelector('#directTouchHint');
const pokeChargeEls = [...document.querySelectorAll('[data-poke-charge]')];
const touchCountLabel = document.querySelector('#touchCount');

const scene = new THREE.Scene();
scene.background = new THREE.Color('#cfe5e3');
scene.fog = new THREE.Fog('#cfe5e3', 24, 49);

const camera = new THREE.PerspectiveCamera(34, innerWidth / innerHeight, 0.1, 100);
camera.position.set(10.7, 16.5, 21.5);
camera.lookAt(0, 0.7, -2.5);

const detectCompactViewport = () => Math.min(innerWidth, innerHeight) < 720 || window.matchMedia?.('(pointer: coarse)').matches;
let compactViewport = detectCompactViewport();
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
renderer.setPixelRatio(Math.min(devicePixelRatio, compactViewport ? 1.4 : 2));
renderer.setSize(innerWidth, innerHeight);
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.shadowMap.autoUpdate = !compactViewport;
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.05;

const hemi = new THREE.HemisphereLight('#fff8e8', '#799a85', 2.25);
scene.add(hemi);
const sun = new THREE.DirectionalLight('#fff0d2', 3.1);
sun.position.set(-9, 18, 12);
sun.castShadow = true;
sun.shadow.mapSize.set(compactViewport ? 1024 : 2048, compactViewport ? 1024 : 2048);
sun.shadow.camera.left = -12;
sun.shadow.camera.right = 12;
sun.shadow.camera.top = 15;
sun.shadow.camera.bottom = -11;
sun.shadow.bias = -0.0004;
sun.shadow.normalBias = .035;
sun.shadow.camera.near = 1;
sun.shadow.camera.far = 72;
scene.add(sun);

const sunTarget = new THREE.Object3D();
scene.add(sunTarget);
sun.target = sunTarget;
const moonFill = new THREE.DirectionalLight('#9fb9e8', .28);
scene.add(moonFill);
moonFill.target = sunTarget;

const skyUniforms = {
  zenithColor: { value: new THREE.Color('#75b8d5') },
  horizonColor: { value: new THREE.Color('#e2f0df') },
  sunDirection: { value: new THREE.Vector3(.7, .5, .2).normalize() },
  sunColor: { value: new THREE.Color('#fff1bf') },
  nightAmount: { value: 0 }
};
const skyDome = new THREE.Mesh(
  new THREE.SphereGeometry(76, 32, 18),
  new THREE.ShaderMaterial({
    side: THREE.BackSide,
    depthWrite: false,
    fog: false,
    toneMapped: false,
    uniforms: skyUniforms,
    vertexShader: `
      varying vec3 vWorldPosition;
      void main() {
        vec4 worldPosition = modelMatrix * vec4(position, 1.0);
        vWorldPosition = worldPosition.xyz;
        gl_Position = projectionMatrix * viewMatrix * worldPosition;
        gl_Position.z = gl_Position.w;
      }
    `,
    fragmentShader: `
      varying vec3 vWorldPosition;
      uniform vec3 zenithColor;
      uniform vec3 horizonColor;
      uniform vec3 sunDirection;
      uniform vec3 sunColor;
      uniform float nightAmount;
      float hash31(vec3 p) {
        p = fract(p * .1031);
        p += dot(p, p.yzx + 33.33);
        return fract((p.x + p.y) * p.z);
      }
      void main() {
        vec3 direction = normalize(vWorldPosition - cameraPosition);
        float heightMix = smoothstep(-.18, .72, direction.y);
        vec3 color = mix(horizonColor, zenithColor, heightMix);
        float sunDot = max(dot(direction, normalize(sunDirection)), 0.0);
        color += sunColor * pow(sunDot, 26.0) * .25;
        color += sunColor * pow(sunDot, 360.0) * 1.5;
        vec3 starCell = floor(direction * 420.0);
        float stars = step(.9973, hash31(starCell)) * smoothstep(.05, .62, direction.y) * nightAmount;
        color += vec3(.82, .9, 1.0) * stars;
        gl_FragColor = vec4(color, 1.0);
      }
    `
  })
);
skyDome.frustumCulled = false;
skyDome.renderOrder = -1000;
scene.add(skyDome);

function createGlowTexture() {
  const glowCanvas = document.createElement('canvas');
  glowCanvas.width = glowCanvas.height = 128;
  const context = glowCanvas.getContext('2d');
  const gradient = context.createRadialGradient(64, 64, 4, 64, 64, 64);
  gradient.addColorStop(0, 'rgba(255,249,207,1)');
  gradient.addColorStop(.18, 'rgba(255,224,145,.92)');
  gradient.addColorStop(.5, 'rgba(255,184,105,.22)');
  gradient.addColorStop(1, 'rgba(255,184,105,0)');
  context.fillStyle = gradient;
  context.fillRect(0, 0, 128, 128);
  return new THREE.CanvasTexture(glowCanvas);
}

const sunDisc = new THREE.Mesh(new THREE.SphereGeometry(.82, 20, 14), new THREE.MeshBasicMaterial({ color: '#fff1b8', fog: false }));
const sunHalo = new THREE.Sprite(new THREE.SpriteMaterial({ map: createGlowTexture(), color: '#ffd39b', transparent: true, depthWrite: false, fog: false }));
sunHalo.scale.set(8, 8, 1);
scene.add(sunDisc, sunHalo);
const nearbyLightPool = Array.from({ length: compactViewport ? 2 : 4 }, () => {
  const light = new THREE.PointLight('#ffc783', 0, 7.5, 2);
  light.castShadow = false; scene.add(light); return light;
});
const lightAnchorPosition = new THREE.Vector3();

const C = {
  ink: '#49372f', orange: '#e88950', orangeLight: '#f4a35e', cream: '#fff3d9',
  white: '#fff8e9', pink: '#ef8b81', brown: '#7d5b45', darkBrown: '#514039',
  goat: '#d9b892', goatLight: '#f1d7b7', red: '#dc6d57', yellow: '#f2bd57',
  road: '#9b9a91', roadLight: '#b2b0a6', grass: '#91b991', green: '#719c78',
  blue: '#78aeb4', sky: '#cfe5e3', box: '#c8985e', cone: '#eb7452'
};

const mats = {};
const blenderTemplates = { cat: null, cow: null, goat: null, town: null };
const environmentMaterials = { windows: new Set(), glows: new Set() };
const gltfLoader = new GLTFLoader();
function mat(name, color) {
  if (!mats[name]) {
    const metallic = /lampPost|metal|canalRail|drain|manhole/i.test(name) ? .22 : 0;
    const roughness = /road|grass|sidewalk/i.test(name) ? .92 : /window|water/i.test(name) ? .28 : .76;
    mats[name] = new THREE.MeshStandardMaterial({ color, roughness, metalness: metallic });
  }
  return mats[name];
}

class SoundEngine {
  constructor() {
    this.ctx = null;
    this.master = null;
    this.musicBus = null;
    this.sfxBus = null;
    this.enabled = true;
    this.nextBeat = 0;
    this.beat = 0;
    this.lastFoot = -1;
    this.nextAmbient = 0;
  }

  async start() {
    if (!this.ctx) {
      this.ctx = new (window.AudioContext || window.webkitAudioContext)();
      this.master = this.ctx.createGain();
      this.musicBus = this.ctx.createGain();
      this.sfxBus = this.ctx.createGain();
      this.master.gain.value = .62;
      this.musicBus.gain.value = .14;
      this.sfxBus.gain.value = .78;
      this.musicBus.connect(this.master);
      this.sfxBus.connect(this.master);
      this.master.connect(this.ctx.destination);
    }
    if (this.ctx.state === 'suspended') await this.ctx.resume();
    this.nextBeat = Math.max(this.nextBeat, this.ctx.currentTime + .04);
  }

  setEnabled(enabled) {
    this.enabled = enabled;
    if (this.master && this.ctx) this.master.gain.setTargetAtTime(enabled ? .62 : .0001, this.ctx.currentTime, .025);
  }

  tone(frequency, duration = .12, options = {}) {
    if (!this.enabled || !this.ctx) return;
    const { type = 'sine', gain = .08, slide = frequency, when = this.ctx.currentTime, bus = this.sfxBus } = options;
    const oscillator = this.ctx.createOscillator();
    const envelope = this.ctx.createGain();
    oscillator.type = type;
    oscillator.frequency.setValueAtTime(Math.max(20, frequency), when);
    oscillator.frequency.exponentialRampToValueAtTime(Math.max(20, slide), when + duration);
    envelope.gain.setValueAtTime(.0001, when);
    envelope.gain.exponentialRampToValueAtTime(gain, when + .012);
    envelope.gain.exponentialRampToValueAtTime(.0001, when + duration);
    oscillator.connect(envelope).connect(bus);
    oscillator.start(when);
    oscillator.stop(when + duration + .03);
  }

  noise(duration = .12, gain = .08, cutoff = 900) {
    if (!this.enabled || !this.ctx) return;
    const length = Math.max(1, Math.floor(this.ctx.sampleRate * duration));
    const buffer = this.ctx.createBuffer(1, length, this.ctx.sampleRate);
    const data = buffer.getChannelData(0);
    for (let i = 0; i < length; i++) data[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / length, 2);
    const source = this.ctx.createBufferSource();
    const filter = this.ctx.createBiquadFilter();
    const envelope = this.ctx.createGain();
    filter.type = 'lowpass'; filter.frequency.value = cutoff;
    envelope.gain.setValueAtTime(gain, this.ctx.currentTime);
    envelope.gain.exponentialRampToValueAtTime(.0001, this.ctx.currentTime + duration);
    source.buffer = buffer; source.connect(filter).connect(envelope).connect(this.sfxBus);
    source.start();
  }

  duckMusic() {
    if (!this.musicBus || !this.ctx) return;
    const now = this.ctx.currentTime;
    this.musicBus.gain.cancelScheduledValues(now);
    this.musicBus.gain.setValueAtTime(this.musicBus.gain.value, now);
    this.musicBus.gain.exponentialRampToValueAtTime(.018, now + .045);
    this.musicBus.gain.exponentialRampToValueAtTime(.14, now + .34);
  }

  sfx(type, intensity = 1) {
    if (!this.enabled || !this.ctx) return;
    const now = this.ctx.currentTime;
    if (type === 'select') {
      this.tone(360, .09, { gain: .05, slide: 480 });
    } else if (type === 'place') {
      this.tone(420, .13, { gain: .08, slide: 690 });
      this.tone(620, .1, { gain: .035, slide: 820, when: now + .045 });
    } else if (type === 'step') {
      this.tone(115 + (this.lastFoot % 2) * 18, .055, { type: 'triangle', gain: .035, slide: 78 });
      this.lastFoot++;
    } else if (type === 'impact') {
      this.duckMusic();
      this.noise(.16, .11 * intensity, 540);
      this.tone(155, .24, { type: 'triangle', gain: .13 * intensity, slide: 54 });
      this.tone(510, .1, { type: 'square', gain: .022, slide: 260 });
    } else if (type === 'boop') {
      this.tone(760, .13, { type: 'sine', gain: .09, slide: 980 });
      this.tone(420, .09, { type: 'triangle', gain: .045, slide: 560, when: now + .03 });
    } else if (type === 'cheekPoke') {
      this.tone(780, .12, { type: 'sine', gain: .085, slide: 1080 });
      this.tone(440, .1, { type: 'triangle', gain: .04, slide: 590, when: now + .025 });
    } else if (type === 'bellyPoke') {
      this.tone(285, .18, { type: 'triangle', gain: .1, slide: 162 });
      this.tone(505, .13, { type: 'sine', gain: .052, slide: 675, when: now + .045 });
    } else if (type === 'goal') {
      [523, 659, 784, 1047].forEach((note, index) => this.tone(note, .3, { gain: .07, slide: note * 1.01, when: now + index * .1 }));
    }
  }

  voice(kind = 'cat', mood = 0) {
    if (!this.enabled || !this.ctx) return;
    const now = this.ctx.currentTime;
    if (kind === 'cow') {
      this.tone(155, .5, { type: 'sawtooth', gain: .035, slide: 112 });
      this.tone(158, .5, { type: 'sine', gain: .075, slide: 108 });
    } else if (kind === 'goat') {
      for (let i = 0; i < 3; i++) this.tone(330 + i * 45, .12, { type: 'triangle', gain: .045, slide: 285 + i * 35, when: now + i * .105 });
    } else {
      const lift = mood * 1.2 + (Math.random() - .5) * 42;
      this.tone(610 + lift, .28, { type: 'triangle', gain: .07, slide: 390 + lift * .3 });
      this.tone(790 + lift, .2, { type: 'sine', gain: .045, slide: 520 + lift * .2, when: now + .12 });
    }
  }

  update(isPlaying, mood = 0) {
    if (!this.enabled || !this.ctx || !isPlaying) return;
    const now = this.ctx.currentTime;
    const melodies = [
      [261.63,329.63,392,523.25,293.66,369.99,440,587.33,329.63,392,493.88,659.25,293.66,349.23,440,523.25],
      [293.66,349.23,440,587.33,261.63,329.63,392,523.25,246.94,293.66,369.99,493.88,261.63,329.63,440,523.25],
      [220,293.66,329.63,440,196,261.63,329.63,392,220,277.18,349.23,440,196,246.94,293.66,392]
    ];
    const notes = melodies[stageIndex] || melodies[0];
    while (this.nextBeat < now + .18) {
      const note = notes[this.beat % notes.length];
      const accent = this.beat % 4 === 0;
      this.tone(note, accent ? .36 : .22, { type: 'sine', gain: accent ? .055 : .032, slide: note, when: this.nextBeat, bus: this.musicBus });
      if (accent) this.tone(note / 2, .4, { type: 'triangle', gain: .022, slide: note / 2, when: this.nextBeat, bus: this.musicBus });
      if (this.beat % 8 === 6) this.tone(note * 1.5, .22, { type: 'sine', gain: .018, slide: note * 1.48, when: this.nextBeat + .08, bus: this.musicBus });
      if (mood > 55 && this.beat % 2 === 1) this.tone(note * 2, .08, { type: 'square', gain: .008, slide: note * 1.8, when: this.nextBeat + .14, bus: this.musicBus });
      this.nextBeat += stageIndex === 2 ? .34 : stageIndex === 1 ? .42 : .375;
      this.beat++;
    }
    if (now >= this.nextAmbient) {
      if (stageIndex === 0) {
        this.tone(1180, .11, { type: 'sine', gain: .018, slide: 1470, when: now + .05, bus: this.musicBus });
        this.tone(1420, .1, { type: 'sine', gain: .014, slide: 1650, when: now + .18, bus: this.musicBus });
      } else if (stageIndex === 1) {
        this.noise(.65, .012, 680);
        this.tone(740, .72, { type: 'sine', gain: .014, slide: 735, when: now + .08, bus: this.musicBus });
      } else {
        this.tone(92, .28, { type: 'triangle', gain: .035, slide: 68, bus: this.musicBus });
        this.tone(1480, .055, { type: 'square', gain: .006, slide: 1320, when: now + .3, bus: this.musicBus });
      }
      this.nextAmbient = now + 4.2 + Math.random() * 3.4;
    }
  }
}

const sound = new SoundEngine();

function mesh(geometry, material, position, scale, parent, shadows = true) {
  const item = new THREE.Mesh(geometry, material);
  if (position) item.position.set(...position);
  if (scale) item.scale.set(...scale);
  item.castShadow = shadows;
  item.receiveShadow = shadows;
  if (parent) parent.add(item);
  return item;
}

function addInkOutline(target, thickness = 1.045, color = '#49372f') {
  if (!target?.isMesh || target.userData.inkOutline) return null;
  const outline = new THREE.Mesh(target.geometry, new THREE.MeshBasicMaterial({ color, side: THREE.BackSide }));
  outline.scale.setScalar(thickness);
  outline.castShadow = false;
  outline.receiveShadow = false;
  outline.renderOrder = -1;
  target.add(outline);
  target.userData.inkOutline = true;
  return outline;
}

function prepareBlenderVisual(visual) {
  visual.traverse(node => {
    if (!node.isMesh) return;
    const role = node.userData.role;
    const characterCaster = /^(body|head|leftEar|rightEar|earL|earR|hornL|hornR|footL|footR|tail)$/.test(node.name);
    node.castShadow = role ? !['glass', 'glow', 'frame', 'trim', 'awning'].includes(role) : characterCaster;
    node.receiveShadow = role !== 'glow';
    if (node.material) {
      node.material = node.material.clone();
      node.material.roughness = Math.max(.72, node.material.roughness ?? .72);
    }
  });
}

function createLoadedHuffCloud(model) {
  const cloud = new THREE.Group();
  cloud.name = 'huffCloud'; cloud.position.set(.18, 1.6, -.99); cloud.visible = false; model.add(cloud);
  [[0,0,.06],[.1,.035,.045],[.19,.08,.03]].forEach(([x,y,s]) => mesh(geo.sphereLow, mat('huff', '#fff5df'), [x,y,0], [s,s*.82,s*.7], cloud, false));
  return cloud;
}

const pokeProxyMaterial = new THREE.MeshBasicMaterial({
  transparent: true, opacity: 0, depthWrite: false, colorWrite: false
});

function setupCatPokeTargets(target) {
  const model = target?.userData?.model;
  if (!model) return;
  target.userData.pokeTargets?.forEach(proxy => proxy.parent?.remove(proxy));
  const createProxy = (name, zone, position, scale) => {
    const proxy = new THREE.Mesh(new THREE.SphereGeometry(1, 16, 12), pokeProxyMaterial);
    proxy.name = name; proxy.position.set(...position); proxy.scale.set(...scale);
    proxy.userData.pokeZone = zone; proxy.castShadow = false; proxy.receiveShadow = false;
    model.add(proxy);
    return proxy;
  };
  const mobileBoost = compactViewport ? 1.18 : 1;
  const cheekL = createProxy('pokeCheekL','cheekL',[-.4,1.82,-.99],[.4*mobileBoost,.34*mobileBoost,.22]);
  const cheekR = createProxy('pokeCheekR','cheekR',[.4,1.82,-.99],[.4*mobileBoost,.34*mobileBoost,.22]);
  const belly = createProxy('pokeBelly','belly',[0,.93,-.68],[.54*mobileBoost,.58*mobileBoost,.25]);
  target.userData.pokeTargets = [cheekL,cheekR,belly];
}

function captureRestPose(userData) {
  const rest = {};
  Object.entries(userData).forEach(([name, part]) => {
    if (!part?.isObject3D) return;
    rest[name] = { position: part.position.clone(), rotation: part.rotation.clone(), scale: part.scale.clone() };
  });
  userData.rest = rest;
}

function restorePart(userData, name) {
  const part = userData[name];
  const rest = userData.rest?.[name];
  if (!part || !rest) return;
  part.position.copy(rest.position); part.rotation.copy(rest.rotation); part.scale.copy(rest.scale);
}

function hydrateCharacter(target, template, type) {
  if (!target || !template) return false;
  const sourceModel = template.getObjectByName('model');
  if (!sourceModel) return false;
  const visual = sourceModel.clone(true);
  visual.name = `blender-${type}`;
  visual.position.set(0, 0, 0); visual.rotation.set(0, 0, 0); visual.scale.set(1, 1, 1);
  prepareBlenderVisual(visual);

  const required = type === 'cat'
    ? ['body','belly','head','leftEar','rightEar','innerL','innerR','maskL','maskR','cheekL','cheekR','eyeL','eyeR','eyeSparkL','eyeSparkR','eyeSparkL2','eyeSparkR2','browL','browR','nose','mouthL','mouthR','pout','armL','armR','pawPadL','pawPadR','footL','footR','tail','tailPivot']
    : type === 'cow'
      ? ['body','head','earL','earR','armL','armR','cheekL','cheekR','tail']
      : ['body','head','beard','hornL','hornR','earL','earR','armL','armR','cane'];
  const refs = Object.fromEntries(required.map(name => [name, visual.getObjectByName(name)]));
  if (required.some(name => !refs[name])) return false;

  const oldModel = target.userData.model;
  if (oldModel) target.remove(oldModel);
  target.add(visual);
  Object.assign(target.userData, refs, { model: visual, blender: true });

  if (type === 'cat') {
    target.userData.frustrationDropL = visual.getObjectByName('frustrationDropL') || mesh(geo.sphereLow, mat('frustrationDrop', '#9ed7df'), [-.48, 1.99, -.99], [.038, .085, .025], visual, false);
    target.userData.frustrationDropR = visual.getObjectByName('frustrationDropR') || mesh(geo.sphereLow, mat('frustrationDrop', '#9ed7df'), [.48, 1.99, -.99], [.038, .085, .025], visual, false);
    target.userData.frustrationDropL.visible = target.userData.frustrationDropR.visible = false;
    target.userData.huffCloud = createLoadedHuffCloud(visual);
    target.userData.stripes = visual.children.filter(node => node.name.startsWith('stripeFront'));
    target.userData.backStripes = visual.children.filter(node => node.name.startsWith('stripeBack'));
    target.userData.rumpLine = visual.getObjectByName('rumpLine');
    ['body','head','leftEar','rightEar','armL','armR','footL','footR','tail'].forEach(name => addInkOutline(target.userData[name], name === 'tail' ? 1.08 : 1.025));
    ['belly','maskL','maskR','cheekL','cheekR'].forEach(name => addInkOutline(target.userData[name], 1.014));
    setupCatPokeTargets(target);
  } else if (type === 'cow') {
    ['body','head','earL','earR','armL','armR','tail'].forEach(name => addInkOutline(target.userData[name], name === 'tail' ? 1.07 : 1.024));
    visual.traverse(node => { if (node.isMesh && /^(belly|cheek|spot)/.test(node.name)) addInkOutline(node, 1.014); });
  } else {
    target.userData.caneBaseY = target.userData.cane.position.y;
    ['body','head','hornL','hornR','earL','earR','armL','armR'].forEach(name => addInkOutline(target.userData[name], 1.024));
    visual.traverse(node => { if (node.isMesh && /^(beardPuff|browPuff)/.test(node.name)) addInkOutline(node, 1.013); });
  }
  captureRestPose(target.userData);
  return true;
}

function applyBlenderBuilding(group) {
  const spec = group?.userData?.buildingSpec;
  if (!spec || !blenderTemplates.town || group.userData.blenderApplied) return false;
  const templateName = spec.variant === 'goal' ? 'building_goal' : `building_${spec.variant}`;
  const source = blenderTemplates.town.getObjectByName(templateName);
  if (!source) return false;
  const building = source.clone(true);
  prepareBlenderVisual(building);
  building.position.set(0, 0, 0); building.rotation.set(0, 0, 0);
  const baseWidth = source.userData.base_width || 4.6;
  const baseHeight = source.userData.base_height || 5.5;
  const baseDepth = source.userData.base_depth || 4.2;
  building.scale.set(spec.w / baseWidth, spec.h / baseHeight, spec.d / baseDepth);
  building.traverse(node => {
    if (!node.isMesh || !node.material) return;
    const role = node.userData.role;
    if (role === 'wall') node.material.color.set(spec.color);
    else if (role === 'roof') node.material.color.set(spec.roof);
    else if (role === 'awning') node.material.color.set(spec.accent);
    else if (role === 'glass') {
      node.material.color.set('#8ebdc4');
      node.material.emissive = new THREE.Color('#ffd79b');
      node.material.emissiveIntensity = 0;
      environmentMaterials.windows.add(node.material);
    }
  });
  group.clear(); group.add(building); group.userData.blenderApplied = true;
  return true;
}

function applyBlenderTownProp(group) {
  const spec = group?.userData?.townProp;
  if (!spec || !blenderTemplates.town || group.userData.blenderApplied) return false;
  const source = blenderTemplates.town.getObjectByName(spec.name);
  if (!source) return false;
  const prop = source.clone(true);
  prepareBlenderVisual(prop);
  prop.position.set(0, 0, 0); prop.rotation.set(0, 0, 0); prop.scale.set(1, 1, 1);
  prop.traverse(node => {
    if (!node.isMesh || !node.material) return;
    const role = node.userData.role;
    if (role === 'leaf' && spec.leaf) node.material.color.set(spec.leaf);
    else if (role === 'glow' && spec.glow) {
      node.material.color.set(spec.glow);
      node.material.emissive = new THREE.Color(spec.glow);
      node.material.emissiveIntensity = 0;
      environmentMaterials.glows.add(node.material);
    }
    else if (role === 'lantern' && spec.lantern) node.material.color.set(spec.lantern);
  });
  group.clear(); group.add(prop); group.userData.blenderApplied = true;
  return true;
}

const geo = {
  sphere: new THREE.SphereGeometry(1, 24, 18),
  sphereLow: new THREE.SphereGeometry(1, 14, 10),
  eye: new THREE.SphereGeometry(1, 16, 12),
  cube: new THREE.BoxGeometry(1, 1, 1),
  cylinder: new THREE.CylinderGeometry(1, 1, 1, 20),
  cone: new THREE.ConeGeometry(1, 1, 20),
  torus: new THREE.TorusGeometry(1, .18, 10, 24),
  plane: new THREE.PlaneGeometry(1, 1),
  circle: new THREE.CircleGeometry(1, 28),
};

function roundedBox(w, h, d, radius, color, parent, position = [0, 0, 0]) {
  const shape = new THREE.Shape();
  const x = -w / 2, y = -h / 2;
  shape.moveTo(x + radius, y);
  shape.lineTo(x + w - radius, y);
  shape.quadraticCurveTo(x + w, y, x + w, y + radius);
  shape.lineTo(x + w, y + h - radius);
  shape.quadraticCurveTo(x + w, y + h, x + w - radius, y + h);
  shape.lineTo(x + radius, y + h);
  shape.quadraticCurveTo(x, y + h, x, y + h - radius);
  shape.lineTo(x, y + radius);
  shape.quadraticCurveTo(x, y, x + radius, y);
  const g = new THREE.ExtrudeGeometry(shape, { depth: d, bevelEnabled: true, bevelSize: radius * .35, bevelThickness: radius * .35, bevelSegments: 2 });
  g.center();
  return mesh(g, mat(`rounded-${color}`, color), position, null, parent);
}

function createEye(parent, x, y, z, scale = 1) {
  const eye = mesh(geo.eye, mat('ink', C.ink), [x, y, z], [.09 * scale, .13 * scale, .075 * scale], parent);
  mesh(geo.eye, mat('eyeSpark', '#fffdf5'), [x - .024 * scale, y + .042 * scale, z - .066 * scale], [.021 * scale, .029 * scale, .012], parent, false);
  return eye;
}

function createBrow(parent, x, y, z, angry = true) {
  const brow = mesh(new THREE.CapsuleGeometry(.035, .18, 4, 8), mat('ink', C.ink), [x, y, z], [1, 1, 1], parent);
  brow.rotation.z = angry ? (x < 0 ? -.9 : .9) : (x < 0 ? -.35 : .35);
  brow.rotation.x = Math.PI / 2;
  return brow;
}

function createCat() {
  const g = new THREE.Group();
  g.name = 'こむぎ';
  const model = new THREE.Group();
  g.add(model);

  // A deliberately infantile silhouette: oversized head, high forehead,
  // pillowy cheeks, tiny torso and feet. The face sits on local -Z.
  const body = mesh(geo.sphere, mat('catOrange', '#f2a45f'), [0, .94, .02], [.62, .71, .54], model);
  const belly = mesh(geo.sphere, mat('cream', C.cream), [0, .9, -.49], [.38, .43, .13], model);
  const head = mesh(geo.sphere, mat('catOrange', '#f2a45f'), [0, 1.94, -.02], [1.03, .92, .84], model);

  const earG = new THREE.ConeGeometry(.41, .86, 3, 2);
  const leftEar = mesh(earG, mat('catOrange', '#f2a45f'), [-.61, 2.72, .01], [.9, 1, .82], model);
  const rightEar = mesh(earG, mat('catOrange', '#f2a45f'), [.61, 2.72, .01], [.9, 1, .82], model);
  leftEar.rotation.z = -.1; rightEar.rotation.z = .1;
  const innerEarG = new THREE.ConeGeometry(.22, .51, 3, 1);
  const innerL = mesh(innerEarG, mat('catInnerEar', '#f48e83'), [-.61, 2.69, -.31], [.8, .82, .42], model);
  const innerR = mesh(innerEarG, mat('catInnerEar', '#f48e83'), [.61, 2.69, -.31], [.8, .82, .42], model);
  innerL.rotation.z = -.1; innerR.rotation.z = .1;

  // Wide cream mask and inflated cheeks keep even the angry face soft.
  const maskL = mesh(geo.sphere, mat('cream', C.cream), [-.27, 1.76, -.71], [.48, .36, .2], model);
  const maskR = mesh(geo.sphere, mat('cream', C.cream), [.27, 1.76, -.71], [.48, .36, .2], model);
  const cheekL = mesh(geo.sphere, mat('catBlush', '#f38f79'), [-.61, 1.79, -.75], [.17, .1, .07], model);
  const cheekR = mesh(geo.sphere, mat('catBlush', '#f38f79'), [.61, 1.79, -.75], [.17, .1, .07], model);
  const frustrationDropL = mesh(geo.sphereLow, mat('frustrationDrop', '#9ed7df'), [-.48, 1.99, -.85], [.038, .085, .025], model, false);
  const frustrationDropR = mesh(geo.sphereLow, mat('frustrationDrop', '#9ed7df'), [.48, 1.99, -.85], [.038, .085, .025], model, false);
  frustrationDropL.rotation.z = -.35; frustrationDropR.rotation.z = .35;
  frustrationDropL.visible = frustrationDropR.visible = false;
  const huffCloud = new THREE.Group(); huffCloud.position.set(.18, 1.6, -.94); huffCloud.visible = false; model.add(huffCloud);
  [[0,0,.06],[.1,.035,.045],[.19,.08,.03]].forEach(([x,y,s]) => mesh(geo.sphereLow, mat('huff', '#fff5df'), [x,y,0], [s,s*.82,s*.7], huffCloud, false));

  const eyeL = mesh(geo.eye, mat('catEye', '#4a3129'), [-.34, 2.1, -.79], [.105, .145, .07], model);
  const eyeR = mesh(geo.eye, mat('catEye', '#4a3129'), [.34, 2.1, -.79], [.105, .145, .07], model);
  const eyeSparkL = mesh(geo.eye, mat('eyeSpark', '#fffdf5'), [-.372, 2.15, -.852], [.029, .039, .015], model, false);
  const eyeSparkR = mesh(geo.eye, mat('eyeSpark', '#fffdf5'), [.308, 2.15, -.852], [.029, .039, .015], model, false);
  const eyeSparkL2 = mesh(geo.eye, mat('eyeSpark', '#fffdf5'), [-.31, 2.055, -.851], [.015, .019, .01], model, false);
  const eyeSparkR2 = mesh(geo.eye, mat('eyeSpark', '#fffdf5'), [.37, 2.055, -.851], [.015, .019, .01], model, false);

  const browGeometry = new THREE.CapsuleGeometry(.026, .17, 5, 10);
  const browL = mesh(browGeometry, mat('ink', C.ink), [-.35, 2.38, -.81], [1, 1, .7], model);
  const browR = mesh(browGeometry, mat('ink', C.ink), [.35, 2.38, -.81], [1, 1, .7], model);
  browL.rotation.set(0, 0, .68);
  browR.rotation.set(0, 0, -.68);

  const nose = mesh(new THREE.ConeGeometry(.075, .09, 3), mat('catNose', '#5a3930'), [0, 1.82, -.93], [1, 1, .55], model);
  nose.rotation.x = Math.PI / 2; nose.rotation.z = Math.PI;
  const mouthL = mesh(new THREE.TorusGeometry(.105, .022, 8, 18, Math.PI), mat('ink', C.ink), [-.096, 1.72, -.91], [1, .72, 1], model);
  const mouthR = mesh(new THREE.TorusGeometry(.105, .022, 8, 18, Math.PI), mat('ink', C.ink), [.096, 1.72, -.91], [1, .72, 1], model);
  mouthL.rotation.z = Math.PI; mouthR.rotation.z = Math.PI;
  const pout = mesh(new THREE.TorusGeometry(.095, .025, 8, 18, Math.PI), mat('ink', C.ink), [0, 1.68, -.925], [1, .8, 1], model);
  pout.visible = false;

  // Three forehead stripes make the silhouette read as a cat from every angle.
  const stripeMat = mat('catStripe', '#dc824b');
  const stripes = [-.25, 0, .25].map((x, i) => {
    const stripe = mesh(new THREE.CapsuleGeometry(.035, .18 - Math.abs(i - 1) * .025, 5, 8), stripeMat, [x, 2.61, -.69], [1, 1, .45], model);
    stripe.rotation.z = x * -.45;
    return stripe;
  });

  const pawG = new THREE.CapsuleGeometry(.13, .2, 7, 12);
  const armL = mesh(pawG, mat('catOrange', '#f2a45f'), [-.51, 1.08, -.39], [1, 1, 1], model);
  const armR = mesh(pawG, mat('catOrange', '#f2a45f'), [.51, 1.08, -.39], [1, 1, 1], model);
  armL.rotation.z = -.48; armR.rotation.z = .48;
  const pawPadL = mesh(geo.sphere, mat('pawCream', '#ffe8c5'), [-.46, .93, -.59], [.13, .1, .045], model);
  const pawPadR = mesh(geo.sphere, mat('pawCream', '#ffe8c5'), [.46, .93, -.59], [.13, .1, .045], model);
  const footL = mesh(geo.sphere, mat('catOrange', '#f2a45f'), [-.35, .28, -.06], [.31, .18, .37], model);
  const footR = mesh(geo.sphere, mat('catOrange', '#f2a45f'), [.35, .28, -.06], [.31, .18, .37], model);
  const tailPivot = new THREE.Group(); tailPivot.position.set(-.56, .73, .25); model.add(tailPivot);
  const tail = mesh(new THREE.TorusGeometry(.43, .105, 12, 24, Math.PI * 1.22), mat('catOrange', '#f2a45f'), [-.03, 0, 0], [1, 1, 1], tailPivot);
  tail.rotation.set(Math.PI / 2, .1, .68);

  // The rear view is visible for most of the walk, so it receives the same
  // authored detail as the face: crown stripes, a tiny rump line and toe marks.
  const backStripes = [-.3, 0, .3].map((x, i) => {
    const stripe = mesh(new THREE.CapsuleGeometry(.034, .17 - Math.abs(i - 1) * .025, 5, 8), stripeMat, [x, 2.35, .75], [1, 1, .45], model);
    stripe.rotation.z = x * .5;
    return stripe;
  });
  const rumpLine = mesh(new THREE.TorusGeometry(.12, .022, 8, 18, Math.PI), mat('catStripe', '#dc824b'), [0, .66, .52], [1, .72, 1], model);
  rumpLine.rotation.z = Math.PI;

  [body, head, leftEar, rightEar, armL, armR, footL, footR, tail].forEach(part => addInkOutline(part, part === tail ? 1.1 : 1.035));

  g.userData = {
    type: 'cat', model, body, belly, head, leftEar, rightEar, innerL, innerR,
    maskL, maskR, cheekL, cheekR, frustrationDropL, frustrationDropR, huffCloud, eyeL, eyeR, eyeSparkL, eyeSparkR, eyeSparkL2, eyeSparkR2,
    browL, browR, nose, mouthL, mouthR, pout, stripes, armL, armR, pawPadL, pawPadR,
    footL, footR, tail, tailPivot, backStripes, rumpLine, angry: 0, radius: .69, baseScale: .86
  };
  captureRestPose(g.userData);
  g.scale.setScalar(.86);
  if (blenderTemplates.cat) hydrateCharacter(g, blenderTemplates.cat, 'cat');
  return g;
}

function addCowSpot(parent, position, scale, rotation = 0) {
  const spot = mesh(geo.sphere, mat('cowSpot', C.darkBrown), position, scale, parent);
  spot.rotation.z = rotation;
  return spot;
}

function createCow() {
  const g = new THREE.Group();
  g.name = 'もちうし';
  const model = new THREE.Group(); model.name = 'procedural-model'; g.add(model);
  const body = mesh(geo.sphere, mat('cowWhite', C.white), [0, 1.05, 0], [1.18, 1.24, .92], model);
  const belly = mesh(geo.sphere, mat('cowBelly', '#f5be62'), [0, .98, -.83], [.72, .77, .13], model);
  const head = mesh(geo.sphere, mat('cowWhite', C.white), [0, 2.05, -.05], [.9, .78, .76], model);
  const earL = mesh(geo.sphere, mat('cowSpot', C.darkBrown), [-.76, 2.37, -.02], [.35, .18, .28], model);
  const earR = mesh(geo.sphere, mat('cowSpot', C.darkBrown), [.76, 2.37, -.02], [.35, .18, .28], model);
  earL.rotation.z = -.55; earR.rotation.z = .55;
  addCowSpot(model, [-.43, 2.38, -.64], [.33, .28, .11], -.4);
  addCowSpot(model, [.64, 1.17, -.68], [.42, .55, .1], .4);
  addCowSpot(model, [-.77, .75, -.55], [.36, .42, .12], -.3);
  const cheekL = mesh(geo.sphere, mat('pink', C.pink), [-.5, 1.93, -.73], [.42, .35, .17], model);
  const cheekR = mesh(geo.sphere, mat('pink', C.pink), [.5, 1.93, -.73], [.42, .35, .17], model);
  const eyeL = createEye(model, -.28, 2.17, -.73, .74);
  const eyeR = createEye(model, .28, 2.17, -.73, .74);
  const nose = mesh(geo.sphere, mat('ink', C.ink), [0, 1.93, -.87], [.06, .045, .04], model);
  const armL = mesh(new THREE.CapsuleGeometry(.11, .2, 5, 8), mat('cowWhite', C.white), [-.54, 1.37, -.86], [1, 1, 1], model);
  const armR = mesh(new THREE.CapsuleGeometry(.11, .2, 5, 8), mat('cowWhite', C.white), [.54, 1.37, -.86], [1, 1, 1], model);
  armL.rotation.z = -.55; armR.rotation.z = .55;
  const footL = mesh(geo.sphere, mat('cowWhite', C.white), [-.65, .19, -.05], [.39, .16, .42], model);
  const footR = mesh(geo.sphere, mat('cowWhite', C.white), [.65, .19, -.05], [.39, .16, .42], model);
  const tail = mesh(new THREE.TorusGeometry(.37, .09, 8, 18, Math.PI * 1.2), mat('cowWhite', C.white), [.93, .72, .35], [1, 1, 1], model);
  tail.rotation.set(Math.PI / 2, 0, -.8);
  [body, head, earL, earR, armL, armR, footL, footR, tail].forEach(part => addInkOutline(part, part === tail ? 1.1 : 1.032));
  g.userData = { type: 'cow', model, body, head, earL, earR, armL, armR, cheekL, cheekR, tail, radius: 1.18, baseScale: .78 };
  captureRestPose(g.userData);
  g.scale.setScalar(.78);
  if (blenderTemplates.cow) hydrateCharacter(g, blenderTemplates.cow, 'cow');
  return g;
}

function createGoat() {
  const g = new THREE.Group();
  g.name = 'もふじい';
  const model = new THREE.Group(); model.name = 'procedural-model'; g.add(model);
  const body = mesh(geo.sphere, mat('goat', C.goat), [0, 1.05, 0], [1.15, 1.25, .92], model);
  const head = mesh(geo.sphere, mat('goat', C.goat), [0, 2.04, -.03], [.94, .78, .77], model);
  const hornL = mesh(new THREE.CapsuleGeometry(.11, .32, 5, 9), mat('horn', '#6c5549'), [-.38, 2.75, -.02], [1, 1, 1], model);
  const hornR = mesh(new THREE.CapsuleGeometry(.11, .32, 5, 9), mat('horn', '#6c5549'), [.38, 2.75, -.02], [1, 1, 1], model);
  hornL.rotation.z = -.13; hornR.rotation.z = .13;
  const earL = mesh(geo.sphere, mat('goat', C.goat), [-.82, 2.16, -.08], [.38, .16, .24], model);
  const earR = mesh(geo.sphere, mat('goat', C.goat), [.82, 2.16, -.08], [.38, .16, .24], model);
  earL.rotation.z = -.4; earR.rotation.z = .4;
  const browCloudL = mesh(geo.sphere, mat('goatFur', C.goatLight), [-.32, 2.39, -.67], [.31, .15, .11], model);
  const browCloudR = mesh(geo.sphere, mat('goatFur', C.goatLight), [.32, 2.39, -.67], [.31, .15, .11], model);
  createEye(model, -.3, 2.15, -.75, .72); createEye(model, .3, 2.15, -.75, .72);
  const nose = mesh(geo.sphere, mat('ink', C.ink), [0, 1.96, -.86], [.09, .06, .05], model);
  const beard = new THREE.Group();
  model.add(beard);
  [[-.38,1.75],[0,1.66],[.38,1.75],[-.25,1.4],[.25,1.4],[0,1.17]].forEach(([x,y], i) => {
    mesh(geo.sphere, mat('goatFur', C.goatLight), [x, y, -.76 - (i > 2 ? .02 : 0)], [.42, .38, .17], beard);
  });
  const armL = mesh(new THREE.CapsuleGeometry(.12, .28, 5, 8), mat('goat', C.goat), [-.86, 1.15, -.2], [1, 1, 1], model);
  const armR = mesh(new THREE.CapsuleGeometry(.12, .28, 5, 8), mat('goat', C.goat), [.86, 1.15, -.2], [1, 1, 1], model);
  armL.rotation.z = -.08; armR.rotation.z = .08;
  const footL = mesh(geo.sphere, mat('goat', C.goat), [-.54, .18, -.05], [.34, .15, .38], model);
  const footR = mesh(geo.sphere, mat('goat', C.goat), [.54, .18, -.05], [.34, .15, .38], model);
  const cane = new THREE.Group(); model.add(cane); cane.position.set(.98, .82, -.37);
  mesh(geo.cylinder, mat('cane', '#72523e'), [0, 0, 0], [.07, 1.45, .07], cane);
  const hook = mesh(new THREE.TorusGeometry(.22, .065, 8, 16, Math.PI), mat('cane', '#72523e'), [0, .76, 0], [1, 1, 1], cane);
  hook.rotation.z = Math.PI / 2;
  [body, head, hornL, hornR, earL, earR, armL, armR, footL, footR].forEach(part => addInkOutline(part, 1.032));
  beard.children.filter(child => child.isMesh).forEach(part => addInkOutline(part, 1.025));
  g.userData = { type: 'goat', model, body, head, beard, hornL, hornR, earL, earR, armL, armR, cane, radius: 1.08, baseScale: .76 };
  captureRestPose(g.userData);
  g.scale.setScalar(.76);
  if (blenderTemplates.goat) hydrateCharacter(g, blenderTemplates.goat, 'goat');
  return g;
}

function createConeObstacle(ghost = false) {
  const g = new THREE.Group();
  const material = ghost ? new THREE.MeshBasicMaterial({ color: C.cone, transparent: true, opacity: .38 }) : mat('cone', C.cone);
  mesh(new THREE.CylinderGeometry(.44, .44, .12, 16), material, [0, .06, 0], null, g);
  mesh(new THREE.ConeGeometry(.31, 1.1, 18), material, [0, .65, 0], null, g);
  const stripeMat = ghost ? material : mat('coneStripe', C.white);
  mesh(new THREE.CylinderGeometry(.245, .29, .17, 18), stripeMat, [0, .56, 0], null, g);
  g.userData = { type: 'cone', radius: .48, value: 16, hit: false };
  return g;
}

function createBoxObstacle(ghost = false) {
  const g = new THREE.Group();
  const material = ghost ? new THREE.MeshBasicMaterial({ color: C.box, transparent: true, opacity: .38 }) : mat('box', C.box);
  const box = mesh(geo.cube, material, [0, .55, 0], [1.05, 1.1, 1.05], g);
  if (!ghost) {
    for (const rot of [Math.PI / 4, -Math.PI / 4]) {
      const slat = mesh(geo.cube, mat('boxDark', '#91643f'), [0, .55, -.535], [.09, 1.25, .045], g);
      slat.rotation.z = rot;
    }
    mesh(geo.cube, mat('boxLight', '#d8ae76'), [0, 1.12, 0], [1.1, .09, 1.1], g);
  }
  g.userData = { type: 'box', radius: .68, value: 24, hit: false, box };
  return g;
}

function createObstacle(type, ghost = false) {
  if (type === 'cone') return createConeObstacle(ghost);
  if (type === 'box') return createBoxObstacle(ghost);
  if (type === 'cow') {
    const cow = createCow();
    if (ghost) cow.traverse(o => { if (o.isMesh) o.material = new THREE.MeshBasicMaterial({ color: '#e5aa8e', transparent: true, opacity: .32 }); });
    cow.userData.value = 34; cow.userData.hit = false;
    return cow;
  }
  const goat = createGoat();
  if (ghost) goat.traverse(o => { if (o.isMesh) o.material = new THREE.MeshBasicMaterial({ color: '#c5a482', transparent: true, opacity: .32 }); });
  goat.userData.value = 42; goat.userData.hit = false;
  return goat;
}

const STAGE_THEMES = [
  {
    id: 'bakery', number: '01', name: 'パン屋への道', destination: 'こむぎパン店', mission: 'にぼしを守れ！', hint: '3回以上むっとさせよう', sky: '#cfe5e3', fog: '#cfe5e3', dayStart: .265,
    grass: '#91b991', road: '#9b9a91', sidewalk: '#ded3c0', curb: '#f0e5d1', accent: '#f2c36a',
    buildings: ['#d5a77e', '#edd49f', '#b8c99a', '#c6a6a0', '#e7c697', '#a5c4c4'],
    roofs: ['#8c6650', '#bd785a', '#779074', '#765d5a', '#b87054', '#607e7c'], goal: '#e8b18b', goalRoof: '#9d6451'
  },
  {
    id: 'canal', number: '02', name: '水辺のより道', destination: '運河の魚市場', mission: '橋まで足止め！', hint: 'うるうるむぅを解放しよう', sky: '#c9e5ed', fog: '#c9e5ed', dayStart: .46,
    grass: '#88b6a2', road: '#929b9c', sidewalk: '#d8ddd4', curb: '#f4eee0', accent: '#6eb7c6',
    buildings: ['#94b8c5', '#f1c990', '#b7cda8', '#d7aab2', '#a9c7d4', '#ead7aa'],
    roofs: ['#5d7c88', '#ad7657', '#6f8b6f', '#8d6671', '#688895', '#a88560'], goal: '#9bc6cf', goalRoof: '#5d7c88'
  },
  {
    id: 'festival', number: '03', name: '夕暮れおまつり', destination: 'ねこ神社の屋台', mission: '屋台を守れ！', hint: 'むぅ度90で限界ぷくぷく', sky: '#edc7b5', fog: '#edc7b5', dayStart: .69,
    grass: '#809d73', road: '#8d8680', sidewalk: '#d5c1a9', curb: '#f5dfc3', accent: '#ef775e',
    buildings: ['#d87967', '#e1a45f', '#8fac91', '#b88a9f', '#d6b568', '#7ea2a3'],
    roofs: ['#744d45', '#8d5f42', '#506e56', '#6e4e60', '#886d3c', '#4f7071'], goal: '#dc806b', goalRoof: '#744d45'
  }
];

function seededRandom(seed) {
  let value = seed % 2147483647;
  return () => ((value = value * 16807 % 2147483647) - 1) / 2147483646;
}

const sessionMapSeed = Math.floor((performance.timeOrigin || Date.now()) % 100000);

function createTree(x, z, scale = 1, parent = scene, theme = STAGE_THEMES[0]) {
  const g = new THREE.Group();
  mesh(geo.cylinder, mat(`treeTrunk-${theme.id}`, '#846145'), [0, .85, 0], [.22, 1.7, .22], g);
  const treeColor = theme.id === 'festival' ? '#6f936a' : theme.id === 'canal' ? '#6eaa91' : C.green;
  mesh(geo.sphereLow, mat(`tree-${theme.id}`, treeColor), [0, 2.15, 0], [1.08, 1.27, 1.08], g);
  mesh(geo.sphereLow, mat(`treeLight-${theme.id}`, new THREE.Color(treeColor).offsetHSL(.02, .02, .08)), [-.45, 2.23, .15], [.7, .82, .7], g);
  g.userData.townProp = { name: 'tree', leaf: treeColor };
  applyBlenderTownProp(g);
  g.position.set(x, 0, z); g.scale.setScalar(scale); parent.add(g);
  return g;
}

function createBuilding({ x, z, w, h, d, color, roof, sign, side = 'left', variant = 'a' }, parent = scene, theme = STAGE_THEMES[0]) {
  const g = new THREE.Group();
  g.position.set(x, 0, z);
  g.rotation.y = side === 'left' ? -Math.PI / 2 : side === 'right' ? Math.PI / 2 : Math.PI;
  const body = roundedBox(w, h, d, .16, color, g, [0, h / 2, 0]);
  body.receiveShadow = true;
  mesh(geo.cube, mat(`roof-${roof}`, roof), [0, h + .14, 0], [w + .22, .28, d + .22], g);
  const frontZ = side === 'end' ? d / 2 + .03 : (side === 'left' ? d / 2 + .03 : d / 2 + .03);
  const windowMat = mat(`windows-${theme.id}`, theme.id === 'festival' ? '#f6d28f' : '#b9d9d4');
  const frameMat = mat(`frames-${theme.id}`, '#fff3dc');
  const cols = Math.max(2, Math.floor(w / 1.5));
  const floors = Math.max(1, Math.floor(h / 1.6));
  for (let yy = 0; yy < floors; yy++) {
    for (let xx = 0; xx < cols; xx++) {
      const wx = (xx - (cols - 1) / 2) * (w * .68 / Math.max(1, cols - 1));
      const wy = .95 + yy * 1.45;
      if (wy > h - .45) continue;
      mesh(geo.cube, frameMat, [wx, wy, frontZ], [.69, .85, .08], g);
      mesh(geo.cube, windowMat, [wx, wy, frontZ + .05], [.52, .66, .035], g, false);
      mesh(geo.cube, frameMat, [wx, wy, frontZ + .08], [.045, .67, .025], g, false);
    }
  }
  if (sign) {
    const awningY = Math.min(h - .3, 1.65);
    mesh(geo.cube, mat(`awningCream-${theme.id}`, '#fff0d4'), [0, awningY, frontZ + .24], [w * .85, .18, .5], g);
    for (let xStripe = -w * .35; xStripe <= w * .35; xStripe += .52) {
      mesh(geo.cube, mat(`awningRed-${theme.id}`, theme.accent), [xStripe, awningY, frontZ + .27], [.25, .2, .52], g);
    }
  }
  g.userData.buildingSpec = { w, h, d, color, roof, accent: theme.accent, variant };
  applyBlenderBuilding(g);
  parent.add(g);
  return g;
}

function createBench(x, z, rotation, parent, theme) {
  const g = new THREE.Group(); g.position.set(x, 0, z); g.rotation.y = rotation; parent.add(g);
  mesh(geo.cube, mat(`bench-${theme.id}`, '#9b6a47'), [0, .58, 0], [1.25, .12, .42], g);
  mesh(geo.cube, mat(`bench-${theme.id}`, '#9b6a47'), [0, .92, .18], [1.25, .58, .1], g);
  for (const lx of [-.48, .48]) mesh(geo.cube, mat(`benchLeg-${theme.id}`, '#5d554c'), [lx, .27, 0], [.1, .54, .32], g);
  g.userData.townProp = { name: 'bench' };
  applyBlenderTownProp(g);
  return g;
}

function createCloud(x, y, z, scale, parent, phaseOffset = 0) {
  const cloud = new THREE.Group();
  cloud.position.set(x, y, z); cloud.scale.setScalar(scale); cloud.userData.phase = phaseOffset;
  const cloudMaterial = mat('livingCloud', '#fff8e9');
  cloudMaterial.transparent = true; cloudMaterial.opacity = .62; cloudMaterial.depthWrite = false;
  [[0,0,0,1.05],[.9,.05,.02,.76],[-.86,-.02,.03,.68],[.2,.28,.04,.7],[-.28,.22,.02,.58]].forEach(([cx,cy,cz,size]) => {
    const puff = mesh(geo.sphereLow, cloudMaterial, [cx,cy,cz], [size,size*.62,size*.55], cloud, false);
    puff.receiveShadow = false;
  });
  parent.add(cloud);
  return cloud;
}

function createFlowerPlanter(x, z, rotation, parent, theme, phaseOffset = 0) {
  const planter = new THREE.Group(); planter.position.set(x, 0, z); planter.rotation.y = rotation; parent.add(planter);
  roundedBox(1.25, .42, .48, .11, '#9a684d', planter, [0, .24, 0]);
  const leafMaterial = mat(`planterLeaf-${theme.id}`, theme.id === 'festival' ? '#557c56' : '#5e9466');
  const flowerMaterial = mat(`planterFlower-${theme.id}`, theme.accent);
  planter.userData.stems = [];
  [-.42,-.14,.14,.42].forEach((px, index) => {
    const stem = new THREE.Group(); stem.position.set(px, .48, 0); stem.userData.phase = phaseOffset + index * .7; planter.add(stem);
    mesh(geo.cylinder, leafMaterial, [0,.18,0],[.025,.36,.025],stem);
    mesh(geo.sphereLow, leafMaterial, [-.08,.16,0],[.12,.07,.06],stem);
    mesh(geo.sphereLow, flowerMaterial, [0,.4,0],[.105,.105,.08],stem);
    planter.userData.stems.push(stem);
  });
  return planter;
}

function createRoadSurfaceDetails(world, theme, route) {
  const patchMaterial = mat(`roadPatch-${theme.id}`, new THREE.Color(theme.road).multiplyScalar(.79));
  [7.4,18.5,31.5,44.2].forEach((distance, index) => {
    const frame = sampleRouteAtDistance(route, Math.min(distance, route.totalLength - 1));
    const position = frame.position.clone().addScaledVector(frame.normal, index % 2 ? 1.2 : -1.15);
    const patch = mesh(geo.circle, patchMaterial, [position.x,.035,position.z],[.42 + index*.07,.18 + index*.025,1],world,false);
    patch.rotation.x = -Math.PI / 2; patch.rotation.z = frame.yaw + index * .47;
  });

  const metal = mat(`manhole-${theme.id}`, '#62645f');
  [12.2,36.8].forEach((distance, index) => {
    const frame = sampleRouteAtDistance(route, Math.min(distance, route.totalLength - 1));
    const position = frame.position.clone().addScaledVector(frame.normal, index ? -1.15 : 1.2);
    const cover = mesh(new THREE.CylinderGeometry(.43,.43,.045,28), metal, [position.x,.045,position.z], null, world);
    cover.receiveShadow = true;
    const ring = mesh(new THREE.TorusGeometry(.28,.025,7,24), mat(`manholeRing-${theme.id}`,'#8b8d87'), [position.x,.075,position.z], [1,1,1], world, false);
    ring.rotation.x = Math.PI / 2;
  });

  [4.6,25.2,49.4].forEach((distance, index) => {
    const frame = sampleRouteAtDistance(route, Math.min(distance, route.totalLength - 1));
    const position = frame.position.clone().addScaledVector(frame.normal, index % 2 ? 2.03 : -2.03);
    const grate = mesh(geo.cube, mat(`drain-${theme.id}`,'#565954'), [position.x,.055,position.z],[.48,.05,.68],world);
    grate.rotation.y = frame.yaw;
    for (let slot=-.25; slot<=.25; slot+=.125) {
      const slotPosition = position.clone().addScaledVector(frame.normal, slot);
      const drainSlot = mesh(geo.cube, mat(`drainSlot-${theme.id}`,'#292d2b'), [slotPosition.x,.086,slotPosition.z],[.035,.012,.52],world,false);
      drainSlot.rotation.y = frame.yaw;
    }
    grate.receiveShadow = true;
  });
}

function createCanalBridge(world) {
  const bridge = new THREE.Group(); bridge.position.set(-9.65, .08, -5.8); world.add(bridge);
  const wood = mat('bridgeWood','#9a684a');
  for (let index=0; index<11; index++) mesh(geo.cube, wood, [(index-5)*.34,.18,0],[.3,.16,2.15],bridge);
  for (const z of [-1.08,1.08]) {
    mesh(geo.cube, mat('bridgeRail','#f2ead9'), [0,1.02,z],[3.75,.1,.1],bridge);
    for (let x=-1.7;x<=1.7;x+=.56) mesh(geo.cylinder, mat('bridgeRail','#f2ead9'), [x,.62,z],[.055,.92,.055],bridge);
  }
  bridge.rotation.z = -.025;
}

function createCanalWater(world) {
  const uniforms = THREE.UniformsUtils.merge([
    THREE.UniformsLib.fog,
    {
      uTime: { value: 0 },
      uSunDirection: { value: sunDirection.clone() },
      uSunColor: { value: new THREE.Color('#fff0bd') },
      uShallow: { value: new THREE.Color('#83d1d1') },
      uDeep: { value: new THREE.Color('#398fae') }
    }
  ]);
  const material = new THREE.ShaderMaterial({
    transparent: true,
    opacity: .88,
    fog: true,
    uniforms,
    vertexShader: `
      uniform float uTime;
      varying vec3 vWorldPosition;
      varying float vWave;
      #include <fog_pars_vertex>
      void main() {
        vec3 transformed = position;
        float waveA = sin(position.y * .72 + uTime * 1.28) * .045;
        float waveB = sin(position.x * 3.4 - position.y * .24 + uTime * 1.92) * .025;
        float waveC = sin(position.y * 1.8 - uTime * .76) * .012;
        transformed.z += waveA + waveB + waveC;
        vWave = waveA + waveB + waveC;
        vec4 worldPosition = modelMatrix * vec4(transformed, 1.0);
        vWorldPosition = worldPosition.xyz;
        vec4 mvPosition = viewMatrix * worldPosition;
        gl_Position = projectionMatrix * mvPosition;
        #include <fog_vertex>
      }
    `,
    fragmentShader: `
      uniform vec3 uSunDirection;
      uniform vec3 uSunColor;
      uniform vec3 uShallow;
      uniform vec3 uDeep;
      varying vec3 vWorldPosition;
      varying float vWave;
      #include <fog_pars_fragment>
      void main() {
        vec3 dx = dFdx(vWorldPosition);
        vec3 dy = dFdy(vWorldPosition);
        vec3 normal = normalize(cross(dx, dy));
        if (normal.y < 0.0) normal *= -1.0;
        vec3 viewDirection = normalize(cameraPosition - vWorldPosition);
        float fresnel = pow(1.0 - max(dot(normal, viewDirection), 0.0), 2.4);
        vec3 reflected = reflect(-normalize(uSunDirection), normal);
        float sparkle = pow(max(dot(reflected, viewDirection), 0.0), 72.0);
        float band = smoothstep(-.055, .07, vWave);
        vec3 color = mix(uDeep, uShallow, .3 + band * .3);
        color = mix(color, vec3(.68,.84,.9), fresnel * .42);
        color += uSunColor * sparkle * 1.6;
        gl_FragColor = vec4(color, .88);
        #include <fog_fragment>
      }
    `
  });
  const water = new THREE.Mesh(new THREE.PlaneGeometry(3.4,39,12,96), material);
  // Keep the animated canal beyond the west promenade. The active route can
  // still reveal the bridge, but never runs through the water or its railing.
  water.position.set(-9.65,.025,-1); water.rotation.x = -Math.PI/2;
  water.castShadow = false; water.receiveShadow = false; water.userData.waterUniforms = uniforms;
  world.add(water);
  return water;
}

function createFestivalGate(world, theme) {
  const gate = new THREE.Group(); gate.position.set(0,0,-12.8); world.add(gate);
  const red = mat('festivalGate','#bb5849');
  for (const x of [-3.45,3.45]) {
    mesh(geo.cylinder, red, [x,2,0],[.18,4,.18],gate);
    mesh(geo.cylinder, mat('festivalGateBase','#594a43'), [x,.26,0],[.28,.52,.28],gate);
  }
  mesh(geo.cube, red, [0,4.05,0],[7.65,.28,.38],gate);
  mesh(geo.cube, red, [0,3.55,0],[6.85,.18,.28],gate);
  const plaque = roundedBox(1.45,.54,.18,.08,theme.goalRoof,gate,[0,3.64,-.22]);
  plaque.castShadow = true;
}

function createFestivalLights(world, theme) {
  const bulbMaterial = mat('festivalBulb','#ffd58b');
  bulbMaterial.emissive = new THREE.Color('#ffb867'); bulbMaterial.emissiveIntensity = 0;
  environmentMaterials.glows.add(bulbMaterial);
  for (const z of [8.2,.3,-7.6]) {
    const points = [];
    for (let index=0;index<=10;index++) {
      const x = -5.1 + index * 1.02;
      const y = 4.15 - Math.sin(index / 10 * Math.PI) * .62;
      points.push(new THREE.Vector3(x,y,z));
      if (index>0 && index<10) mesh(geo.sphereLow, bulbMaterial, [x,y-.08,z],[.1,.13,.1],world,false);
    }
    const wire = new THREE.Line(new THREE.BufferGeometry().setFromPoints(points), new THREE.LineBasicMaterial({color:'#4b403b'}));
    world.add(wire);
  }
}

function createDistantScenery(world, theme, random) {
  const hillMaterial = mat(`distantHill-${theme.id}`, new THREE.Color(theme.grass).multiplyScalar(.72));
  for (let index=0; index<9; index++) {
    const x = -24 + index * 6 + (random()-.5)*2;
    const hill = mesh(geo.sphereLow, hillMaterial, [x,3.1,-25-random()*4],[4.8+random()*2,3.8+random()*2,3.6],world,false);
    hill.receiveShadow = false;
  }
  const silhouetteMaterial = mat(`distantBuilding-${theme.id}`, new THREE.Color(theme.buildings[0]).multiplyScalar(.68));
  for (let index=0; index<8; index++) {
    const side = index%2 ? 1 : -1;
    const height = 5 + random()*6;
    const distant = mesh(geo.cube, silhouetteMaterial, [side*(13+random()*8),height/2,-12+index*4.6],[3+random()*2,height,3.5],world,false);
    distant.receiveShadow = false;
  }
}

const ROUTE_PATTERNS = [
  [[0,14],[0,8],[-5.8,8],[-5.8,2],[0,2],[0,-4.5],[5.8,-4.5],[5.8,-10.5],[0,-10.5],[0,-16.4]],
  [[0,14],[0,9],[5.8,9],[5.8,3],[0,3],[0,-3.5],[-5.8,-3.5],[-5.8,-9.5],[0,-9.5],[0,-16.4]],
  [[0,14],[-5.8,14],[-5.8,7],[0,7],[0,.5],[5.8,.5],[5.8,-6],[-5.8,-6],[-5.8,-12],[0,-12],[0,-16.4]]
];

function buildStageRoute(themeIndex) {
  const mirror = (sessionMapSeed + themeIndex * 37) % 2 ? -1 : 1;
  const points = ROUTE_PATTERNS[themeIndex].map(([x,z]) => new THREE.Vector3(x * mirror, 0, z));
  const segments = [];
  let totalLength = 0;
  for (let index = 0; index < points.length - 1; index++) {
    const start = points[index];
    const end = points[index + 1];
    const direction = end.clone().sub(start).setY(0);
    const length = direction.length();
    direction.normalize();
    segments.push({
      start, end, direction, length, startDistance: totalLength,
      endDistance: totalLength + length,
      yaw: Math.atan2(-direction.x, -direction.z),
      index
    });
    totalLength += length;
  }
  return { points, segments, totalLength, streetWidth: 4.9 };
}

function projectPointToRoute(point, route) {
  if (!route?.segments?.length) return null;
  let best = null;
  const point2 = new THREE.Vector3(point.x, 0, point.z);
  route.segments.forEach(segment => {
    const fromStart = point2.clone().sub(segment.start);
    const localDistance = THREE.MathUtils.clamp(fromStart.dot(segment.direction), 0, segment.length);
    const projected = segment.start.clone().addScaledVector(segment.direction, localDistance);
    const offset = point2.clone().sub(projected);
    const distance = offset.length();
    const normal = new THREE.Vector3(-segment.direction.z, 0, segment.direction.x);
    const lateral = offset.dot(normal);
    if (!best || distance < best.distance) {
      best = {
        point: projected, distance, lateral, normal,
        tangent: segment.direction.clone(), yaw: segment.yaw,
        along: segment.startDistance + localDistance,
        segmentIndex: segment.index
      };
    }
  });
  return best;
}

function sampleRouteAtDistance(route, distance) {
  if (!route?.segments?.length) return null;
  const clamped = THREE.MathUtils.clamp(distance, 0, route.totalLength);
  const segment = route.segments.find(item => clamped <= item.endDistance + .0001) || route.segments.at(-1);
  const localDistance = THREE.MathUtils.clamp(clamped - segment.startDistance, 0, segment.length);
  const position = segment.start.clone().addScaledVector(segment.direction, localDistance);
  const tangent = segment.direction.clone();
  const normal = new THREE.Vector3(-tangent.z, 0, tangent.x);
  return { position, tangent, normal, yaw: segment.yaw, segmentIndex: segment.index, distance: clamped };
}

function createRoutePawprints(world, theme, route) {
  const material = mat(`routePaws-${theme.id}`, new THREE.Color(theme.accent).lerp(new THREE.Color('#fff4dc'), .32));
  material.transparent = true; material.opacity = .42;
  route.segments.forEach((segment, segmentIndex) => {
    for (let distance = 1.5; distance < segment.length - .6; distance += 2.6) {
      const center = segment.start.clone().addScaledVector(segment.direction, distance);
      const normal = new THREE.Vector3(-segment.direction.z, 0, segment.direction.x);
      const side = (Math.floor(distance / 2.6) + segmentIndex) % 2 ? 1 : -1;
      const paw = new THREE.Group(); paw.position.copy(center).addScaledVector(normal, side * .34); paw.position.y = .041; world.add(paw);
      const pad = mesh(geo.circle, material, [0,0,0],[.16,.2,1],paw,false); pad.rotation.x = -Math.PI/2;
      for (const [x,z,s] of [[-.12,-.18,.07],[0,-.23,.075],[.12,-.18,.07]]) {
        const toe = mesh(geo.circle, material, [x,.002,z],[s,s*1.08,1],paw,false); toe.rotation.x = -Math.PI/2;
      }
      paw.rotation.y = segment.yaw;
    }
  });
}

function createStreetNetwork(world, theme, route) {
  const streets = new THREE.Group(); streets.name = `streets-${theme.id}`; world.add(streets);
  streets.userData.surfaces = [];
  const roadMaterial = mat(`road-${theme.id}`, theme.road);
  const sidewalkMaterial = mat(`sidewalk-${theme.id}`, theme.sidewalk);
  const curbMaterial = mat(`curb-${theme.id}`, theme.curb);
  const lineMaterial = mat(`roadLine-${theme.id}`, '#e8dfc9');
  const halfWidth = route.streetWidth / 2;

  route.segments.forEach((segment, segmentIndex) => {
    const center = segment.start.clone().add(segment.end).multiplyScalar(.5);
    const length = segment.length + route.streetWidth * .92;
    const roadSurface = mesh(geo.cube, roadMaterial, [center.x,.005,center.z],[route.streetWidth,.035,length],streets,false);
    roadSurface.rotation.y = segment.yaw; roadSurface.receiveShadow = true; roadSurface.userData.isRoad = true;
    roadSurface.userData.segmentIndex = segmentIndex; streets.userData.surfaces.push(roadSurface);

    const normal = new THREE.Vector3(-segment.direction.z, 0, segment.direction.x);
    const edgeLength = segment.length - route.streetWidth * 1.05;
    if (segment.length > 8.2 && edgeLength > 2.5) {
      for (const side of [-1,1]) {
        const sidewalkCenter = center.clone().addScaledVector(normal, side * (halfWidth + .5));
        const sidewalk = mesh(geo.cube, sidewalkMaterial, [sidewalkCenter.x,.1,sidewalkCenter.z],[.9,.2,edgeLength],streets);
        sidewalk.rotation.y = segment.yaw; sidewalk.receiveShadow = true;
        const curbCenter = center.clone().addScaledVector(normal, side * (halfWidth + .04));
        const curb = mesh(geo.cube, curbMaterial, [curbCenter.x,.14,curbCenter.z],[.1,.27,edgeLength],streets);
        curb.rotation.y = segment.yaw;
      }
    }
    for (let distance = 2.2; distance < segment.length - .8; distance += 4.25) {
      const marker = segment.start.clone().addScaledVector(segment.direction, distance);
      const dash = mesh(geo.cube, lineMaterial, [marker.x,.034,marker.z],[.1,.026,1.6],streets,false);
      dash.rotation.y = segment.yaw;
    }
  });

  route.points.slice(1,-1).forEach((turn, index) => {
    const intersection = mesh(geo.cube, roadMaterial, [turn.x,.012,turn.z],[route.streetWidth, .04, route.streetWidth],streets,false);
    intersection.receiveShadow = true; intersection.userData.isRoad = true; intersection.userData.segmentIndex = index;
    streets.userData.surfaces.push(intersection);
    // Continue selected corners beyond the active itinerary. These lower,
    // non-interactive branches make the route read as one journey through a
    // connected town instead of a road generated solely under the cat.
    if (index % 2 === 0) {
      const incoming = route.segments[index].direction;
      const outgoing = route.segments[index + 1].direction;
      const branchMaterial = mat(`sideStreet-${theme.id}`, new THREE.Color(theme.road).multiplyScalar(.94));
      [incoming, outgoing.clone().multiplyScalar(-1)].forEach((direction, branchIndex) => {
        const branchLength = 3.7;
        const branchEnd = turn.clone().addScaledVector(direction, branchLength);
        if (theme.id === 'canal' && branchEnd.x < -7.75) return;
        const branchCenter = turn.clone().addScaledVector(direction, branchLength * .5);
        const branch = mesh(geo.cube, branchMaterial, [branchCenter.x,-.015,branchCenter.z],
          [route.streetWidth * .92,.026,branchLength + route.streetWidth * .72],streets,false);
        branch.rotation.y = Math.atan2(-direction.x, -direction.z);
        branch.receiveShadow = true;
        branch.name = `ambient-side-street-${index}-${branchIndex}`;
      });
    }
    const next = route.segments[index + 1];
    const normal = new THREE.Vector3(-next.direction.z, 0, next.direction.x);
    for (let stripe = -2; stripe <= 2; stripe++) {
      const stripePosition = turn.clone().addScaledVector(next.direction, .82).addScaledVector(normal, stripe * .66);
      const crosswalk = mesh(geo.cube, lineMaterial, [stripePosition.x,.034,stripePosition.z],[.34,.016,.78],streets,false);
      crosswalk.rotation.y = next.yaw + Math.PI / 2;
    }
  });

  for (const x of [-8.72,8.72]) {
    const outerWalk = mesh(geo.cube, sidewalkMaterial, [x,.11,-1],[.96,.22,38],streets);
    outerWalk.receiveShadow = true;
    mesh(geo.cube, curbMaterial, [x + (x < 0 ? .5 : -.5),.15,-1],[.11,.3,38],streets);
  }

  const start = route.points[0];
  const startDirection = route.segments[0].direction;
  const startNormal = new THREE.Vector3(-startDirection.z,0,startDirection.x);
  for (let offset = -2; offset <= 2; offset++) {
    const position = start.clone().addScaledVector(startNormal, offset * .72);
    const tile = mesh(geo.cube, mat(`startLine-${theme.id}`, theme.accent), [position.x,.045,position.z],[.42,.035,.8],streets,false);
    tile.rotation.y = route.segments[0].yaw;
  }
  createRoutePawprints(world, theme, route);
  return streets;
}

function createDestinationMarker(world, theme, route) {
  const destination = route.points.at(-1);
  const marker = new THREE.Group(); marker.name = 'destination-marker'; marker.position.copy(destination); world.add(marker);
  const ringMaterial = mat(`destination-${theme.id}`, theme.accent);
  ringMaterial.emissive = new THREE.Color(theme.accent); ringMaterial.emissiveIntensity = .25;
  environmentMaterials.glows.add(ringMaterial);
  const ring = mesh(new THREE.TorusGeometry(.72,.075,10,36), ringMaterial, [0,.06,0], null, marker,false); ring.rotation.x = Math.PI/2;
  for (const x of [-1.35,1.35]) mesh(geo.cylinder, mat(`goalPost-${theme.id}`,theme.goalRoof), [x,1.25,0],[.085,2.5,.085],marker);
  mesh(geo.cube, mat(`goalBanner-${theme.id}`,theme.goal), [0,2.35,0],[2.9,.5,.12],marker);
  const beaconMaterial = mat(`goalBeacon-${theme.id}`, '#fff2b7');
  beaconMaterial.emissive = new THREE.Color('#ffd98a'); beaconMaterial.emissiveIntensity = .35; environmentMaterials.glows.add(beaconMaterial);
  mesh(geo.sphereLow, beaconMaterial, [0,2.36,-.12],[.16,.16,.1],marker,false);
  marker.userData.ring = ring;
  return marker;
}

function createWorld(themeIndex = 0) {
  const theme = STAGE_THEMES[themeIndex];
  const random = seededRandom(sessionMapSeed + 410 + themeIndex * 977);
  const world = new THREE.Group();
  world.name = `stage-${theme.id}`;
  world.userData.lanterns = [];
  world.userData.trees = [];
  world.userData.clouds = [];
  world.userData.plants = [];
  world.userData.lightAnchors = [];
  world.userData.water = null;
  scene.add(world);
  const route = buildStageRoute(themeIndex);
  world.userData.route = route;
  const ground = mesh(geo.plane, mat(`grass-${theme.id}`, theme.grass), [0, -.05, -2], [50, 52, 1], world);
  ground.rotation.x = -Math.PI / 2; ground.castShadow = false;
  const stageRoad = createStreetNetwork(world, theme, route);
  createRoadSurfaceDetails(world, theme, route);
  world.userData.destinationMarker = createDestinationMarker(world, theme, route);
  createDistantScenery(world, theme, random);

  const buildingSlots = [
    [-11.2, 10.8, 'left'], [11.25, 7.2, 'right'], [-11.3, 2.6, 'left'], [11.35, -2.2, 'right'], [-11.2, -8.6, 'left'], [11.25, -12.2, 'right']
  ];
  buildingSlots.forEach(([x, z, side], index) => {
    const canalPush = theme.id === 'canal' && x < 0 ? -2.3 : 0;
    createBuilding({
      x: x + canalPush, z: z + (random() - .5) * 1.2, w: 4.8 + random() * 1.3,
      h: 4.7 + random() * 3.2, d: 4.6 + random() * .8, color: theme.buildings[index], roof: theme.roofs[index],
      sign: index % 3 === themeIndex % 3, side, variant: ['a', 'b', 'c'][index % 3]
    }, world, theme);
  });
  createBuilding({ x: 0, z: -20.2, w: 8.3, h: 6.2, d: 4.5, color: theme.goal, roof: theme.goalRoof, sign: true, side: 'end', variant: 'goal' }, world, theme);

  [[-8.65,13.3,.75],[8.7,11.7,.82],[-8.7,5.1,.75],[8.75,1.5,.72],[-8.7,-5.9,.85],[8.75,-8.3,.72],[-8.65,-14.1,.78],[8.7,-15.8,.8]].forEach((treeSpec, index) => {
    const tree = createTree(...treeSpec, world, theme); tree.userData.windPhase = index * .83; world.userData.trees.push(tree);
  });
  for (let index=0; index<7; index++) {
    world.userData.clouds.push(createCloud(-19+random()*38,12.5+random()*3.5,-22+random()*38,.5+random()*.45,world,index*.91));
  }
  for (const [x, z] of [[-3.05,11],[3.05,5],[-3.05,-1],[3.05,-7],[-3.05,-13]]) {
    const lamp = new THREE.Group(); lamp.position.set(x,0,z); world.add(lamp);
    mesh(geo.cylinder, mat(`lampPost-${theme.id}`,'#5c5c55'), [0,1.25,0],[.05,2.5,.05],lamp);
    mesh(geo.sphereLow, mat(`lamp-${theme.id}`, theme.id === 'festival' ? '#ffb76f' : '#ffe7a5'), [0,2.52,0],[.25,.25,.25],lamp);
    mesh(geo.cylinder, mat(`lampPost-${theme.id}`,'#5c5c55'), [0,2.76,0],[.17,.12,.17],lamp);
    lamp.userData.townProp = { name: 'lamp', glow: theme.id === 'festival' ? '#ffb76f' : '#ffe7a5' };
    lamp.userData.lightOffsetY = 2.55; world.userData.lightAnchors.push(lamp);
    applyBlenderTownProp(lamp);
  }

  if (theme.id === 'canal') {
    const water = createCanalWater(world);
    world.userData.water = water;
    for (let z = -17; z < 17; z += 2.1) mesh(geo.cylinder, mat('canalRail', '#edf1e8'), [-7.94, .56, z], [.055, 1.05, .055], world);
    createCanalBridge(world);
    createBench(8.6, 7.8, -Math.PI / 2, world, theme); createBench(8.6, -7.6, -Math.PI / 2, world, theme);
  } else if (theme.id === 'festival') {
    createFestivalGate(world, theme);
    createFestivalLights(world, theme);
    for (let z = -15; z < 14; z += 3.3) {
      for (const x of [-5.18, 5.18]) {
        const lantern = new THREE.Group(); lantern.position.set(x, 2.65, z); world.add(lantern);
        lantern.userData.baseY = lantern.position.y;
        lantern.userData.phase = z * .31 + x;
        world.userData.lanterns.push(lantern);
        lantern.userData.lightOffsetY = 0; world.userData.lightAnchors.push(lantern);
        mesh(geo.cylinder, mat('lanternRed', '#e96355'), [0, 0, 0], [.2, .34, .2], lantern);
        mesh(geo.cylinder, mat('lanternGlow', '#ffd68b'), [0, 0, 0], [.14, .36, .14], lantern, false);
        lantern.userData.townProp = { name: 'lantern', lantern: '#e96355', glow: '#ffd68b' };
        applyBlenderTownProp(lantern);
      }
    }
    createBench(-8.6, 6.7, Math.PI / 2, world, theme); createBench(8.6, -5.2, -Math.PI / 2, world, theme);
  } else {
    createBench(-8.6, 6.4, Math.PI / 2, world, theme); createBench(8.6, -8.1, -Math.PI / 2, world, theme);
  }
  const planterSpecs = theme.id === 'canal' ? [[8.55,11,-Math.PI/2],[8.55,-1,-Math.PI/2],[8.55,-12,-Math.PI/2]] : [[-8.55,9,Math.PI/2],[8.55,3,-Math.PI/2],[-8.55,-5,Math.PI/2],[8.55,-12,-Math.PI/2]];
  planterSpecs.forEach(([x,z,rotation],index) => {
    const planter = createFlowerPlanter(x,z,rotation,world,theme,index*.8); world.userData.plants.push(...planter.userData.stems);
  });
  return { root: world, road: stageRoad, route, theme };
}

const stageWorlds = [];
let stageIndex = 0;
let worldRoot = null;
let road = null;
let activeRoute = null;
const routeState = { distance: 0, lateral: 0, segmentIndex: 0 };
const catRouteDirection = new THREE.Vector3(0,0,-1);
const catRouteNormal = new THREE.Vector3(1,0,0);
let dayProgress = STAGE_THEMES[0].dayStart;
let previousClockMinute = -1;
function loadStage(index) {
  stageIndex = (index + STAGE_THEMES.length) % STAGE_THEMES.length;
  if (worldRoot) worldRoot.visible = false;
  stageWorlds[stageIndex] ||= createWorld(stageIndex);
  const stage = stageWorlds[stageIndex];
  worldRoot = stage.root; worldRoot.visible = true; road = stage.road; activeRoute = stage.route;
  routeState.distance = 0; routeState.lateral = 0; routeState.segmentIndex = 0;
  catRouteDirection.copy(activeRoute.segments[0].direction);
  catRouteNormal.set(-catRouteDirection.z,0,catRouteDirection.x);
  dayProgress = stage.theme.dayStart;
  previousClockMinute = -1;
  scene.background = new THREE.Color(stage.theme.sky);
  scene.fog.color.set(stage.theme.fog);
  document.querySelector('#stageNumber').textContent = stage.theme.number;
  document.querySelector('#stageName').textContent = stage.theme.name;
  destinationName.textContent = stage.theme.destination;
  destinationDistance.textContent = `${Math.ceil(activeRoute.totalLength)}m`;
  document.querySelector('.mission-card strong').textContent = stage.theme.mission;
  document.querySelector('.mission-card p').textContent = stage.theme.hint;
}
loadStage(0);
const cat = createCat();
setupCatPokeTargets(cat);
const introCow = createCow();
const introGoat = createGoat();
scene.add(cat, introCow, introGoat);
cat.position.set(0, 0, 2.6); cat.rotation.y = Math.PI + .24;
introGoat.position.set(-1.85, 0, 3.25); introGoat.rotation.y = Math.PI + .16;
introCow.position.set(1.75, 0, 3.1); introCow.rotation.y = Math.PI + .3;

const shadowDiscMat = new THREE.MeshBasicMaterial({ color: '#4f5548', transparent: true, opacity: .11, depthWrite: false });
function addBlobShadow(target, scale = 1) {
  const s = mesh(new THREE.CircleGeometry(1, 32), shadowDiscMat, [0, .015, .08], [scale, scale * .45, 1], target, false);
  s.rotation.x = -Math.PI / 2;
  return s;
}
addBlobShadow(cat, 1); addBlobShadow(introCow, 1.25); addBlobShadow(introGoat, 1.2);

let selectedType = 'cone';
let ghost = null;
let obstacles = [];
let elapsed = 0;
let score = 0;
let hits = 0;
let combo = 1;
let maxCombo = 1;
let lastHitAt = -99;
let catStopTimer = 0;
let catMood = 0;
let speechTimer = 0;
let toastTimer = 0;
let cameraShake = 0;
let soundOn = true;
let phase = 'intro';
let firstPlacement = true;
let catAction = null;
let cameraReaction = 0;
let cameraReactionLength = 0;
let cameraSide = 1;
let boopsRemaining = 0;
let totalBoops = 0;
let lastStepSign = 0;
let goalOrbit = 0;
let cameraMode = 0;
let cameraModeTimer = 0;
let cameraModeDuration = 6.8;
let cameraCutPending = true;
let catAnticipation = 0;
let directPokeAction = null;
let pokeCharges = 3;
let pokeRecharge = 0;
let pokeChain = 0;
let lastPokeAt = -99;
let pokeLockout = 0;
let directPokes = 0;
let pokeTutorial = true;
const particles = [];
const stocks = { cone: Infinity, box: 4, cow: 2, goat: 1 };
const pointer = new THREE.Vector2();
const raycaster = new THREE.Raycaster();
const groundPoint = new THREE.Vector3();
let placementProjection = null;
const clock = new THREE.Clock();
const cameraLook = new THREE.Vector3(0, .7, -2.5);
const sunDirection = new THREE.Vector3();
const environmentPalette = {
  dayTop: new THREE.Color('#69add1'), dayHorizon: new THREE.Color('#d9eee4'),
  twilightTop: new THREE.Color('#8f9fc3'), twilightHorizon: new THREE.Color('#f3a477'),
  nightTop: new THREE.Color('#07152f'), nightHorizon: new THREE.Color('#263954'),
  daylight: new THREE.Color('#fff4d2'), sunset: new THREE.Color('#ff9a68'),
  dayGround: new THREE.Color('#789681'), nightGround: new THREE.Color('#15243a'), hemiDay: new THREE.Color('#fff5dd')
};
const environmentScratch = { top: new THREE.Color(), horizon: new THREE.Color(), sun: new THREE.Color(), ground: new THREE.Color() };
let lastEnvironmentLightLevel = -1;
let mobileShadowAccumulator = 0;

function updateEnvironment(dt) {
  const advance = phase === 'playing' ? .00325 : phase === 'intro' ? .00055 : .0002;
  dayProgress = (dayProgress + dt * advance) % 1;
  const solarAngle = (dayProgress - .25) * Math.PI * 2;
  const sunHeight = Math.sin(solarAngle);
  sunDirection.set(Math.cos(solarAngle) * .82, sunHeight, .32).normalize();
  const daylight = THREE.MathUtils.smoothstep(sunHeight, -.16, .28);
  const twilight = THREE.MathUtils.clamp(1 - Math.abs(sunHeight) / .34, 0, 1) * THREE.MathUtils.smoothstep(sunHeight, -.24, .16);
  const night = 1 - daylight;

  environmentScratch.top.copy(environmentPalette.nightTop).lerp(environmentPalette.dayTop, daylight).lerp(environmentPalette.twilightTop, twilight * .62);
  environmentScratch.horizon.copy(environmentPalette.nightHorizon).lerp(environmentPalette.dayHorizon, daylight).lerp(environmentPalette.twilightHorizon, twilight * .88);
  environmentScratch.sun.copy(environmentPalette.daylight).lerp(environmentPalette.sunset, twilight * .92);
  environmentScratch.ground.copy(environmentPalette.nightGround).lerp(environmentPalette.dayGround, daylight);
  skyUniforms.zenithColor.value.copy(environmentScratch.top);
  skyUniforms.horizonColor.value.copy(environmentScratch.horizon);
  skyUniforms.sunDirection.value.copy(sunDirection);
  skyUniforms.sunColor.value.copy(environmentScratch.sun);
  skyUniforms.nightAmount.value = THREE.MathUtils.smoothstep(night, .28, .92);

  sunTarget.position.set(cat.position.x * .3, 0, cat.position.z - 2.5);
  sun.position.copy(sunTarget.position).addScaledVector(sunDirection, 36);
  sun.color.copy(environmentScratch.sun);
  sun.intensity = .18 + daylight * 3.55;
  moonFill.position.copy(sunTarget.position).addScaledVector(sunDirection, -28);
  moonFill.intensity = .08 + night * .62;
  hemi.color.copy(environmentScratch.horizon).lerp(environmentPalette.hemiDay, daylight * .34);
  hemi.groundColor.copy(environmentScratch.ground);
  hemi.intensity = .48 + daylight * 1.72;
  scene.fog.color.copy(environmentScratch.horizon).lerp(environmentScratch.top, .16);
  scene.fog.near = 21 + daylight * 4;
  scene.fog.far = 43 + daylight * 8;
  renderer.toneMappingExposure = .68 + daylight * .42 + twilight * .08;

  skyDome.position.copy(camera.position);
  const visibleSun = THREE.MathUtils.smoothstep(sunHeight, -.1, .08);
  sunDisc.position.copy(camera.position).addScaledVector(sunDirection, 52);
  sunHalo.position.copy(sunDisc.position);
  sunDisc.visible = visibleSun > .02;
  sunHalo.visible = visibleSun > .02;
  sunDisc.material.color.copy(environmentScratch.sun);
  sunHalo.material.color.copy(environmentScratch.sun);
  sunHalo.material.opacity = visibleSun * (.62 + twilight * .25);
  if (compactViewport) {
    mobileShadowAccumulator += dt;
    if (mobileShadowAccumulator > .065) {
      mobileShadowAccumulator = 0;
      renderer.shadowMap.needsUpdate = true;
    }
  }

  const lightLevel = Math.round(THREE.MathUtils.clamp(night + twilight * .25, 0, 1) * 16) / 16;
  if (lightLevel !== lastEnvironmentLightLevel) {
    lastEnvironmentLightLevel = lightLevel;
    environmentMaterials.windows.forEach(material => { material.emissiveIntensity = lightLevel * 2.35; });
    environmentMaterials.glows.forEach(material => { material.emissiveIntensity = .12 + lightLevel * 3.2; });
  }
  const anchors = worldRoot?.userData.lightAnchors ? [...worldRoot.userData.lightAnchors] : [];
  anchors.sort((a, b) => {
    const adx = a.position.x - cat.position.x, adz = a.position.z - cat.position.z;
    const bdx = b.position.x - cat.position.x, bdz = b.position.z - cat.position.z;
    return adx * adx + adz * adz - bdx * bdx - bdz * bdz;
  });
  nearbyLightPool.forEach((light, index) => {
    const anchor = anchors[index];
    if (!anchor || lightLevel < .08) { light.intensity = 0; return; }
    anchor.getWorldPosition(lightAnchorPosition);
    light.position.copy(lightAnchorPosition);
    light.position.y += anchor.userData.lightOffsetY || 0;
    light.intensity = lightLevel * (compactViewport ? 14 : 18);
  });

  const clockMinute = Math.floor(dayProgress * 1440) % 1440;
  if (clockMinute !== previousClockMinute) {
    previousClockMinute = clockMinute;
    const hours = Math.floor(clockMinute / 60);
    const minutes = clockMinute % 60;
    worldTimeLabel.textContent = `${String(hours).padStart(2, '0')}:${String(minutes).padStart(2, '0')}`;
    const period = hours < 5 || hours >= 20 ? 'night' : hours < 9 ? 'sunrise' : hours < 17 ? 'day' : 'sunset';
    dayLabel.textContent = period === 'night' ? '星あかり' : period === 'sunrise' ? '朝焼け' : period === 'day' ? 'おひさま' : '夕焼け';
    worldClock.dataset.period = period;
  }
}

function setGhost(type) {
  if (ghost) scene.remove(ghost);
  ghost = createObstacle(type, true);
  ghost.rotation.y = Math.PI;
  ghost.visible = false;
  ghost.renderOrder = 5;
  ghost.traverse(o => { if (o.isMesh) { o.castShadow = false; o.receiveShadow = false; } });
  scene.add(ghost);
}
setGhost(selectedType);

async function loadProductionBlenderAssets() {
  const [catAsset, cowAsset, goatAsset, townAsset] = await Promise.all([
    gltfLoader.loadAsync('/models/komugi.glb'),
    gltfLoader.loadAsync('/models/mochiushi.glb'),
    gltfLoader.loadAsync('/models/mofujii.glb'),
    gltfLoader.loadAsync('/models/town_kit.glb')
  ]);
  blenderTemplates.cat = catAsset.scene;
  blenderTemplates.cow = cowAsset.scene;
  blenderTemplates.goat = goatAsset.scene;
  blenderTemplates.town = townAsset.scene;
  hydrateCharacter(cat, blenderTemplates.cat, 'cat');
  hydrateCharacter(introCow, blenderTemplates.cow, 'cow');
  hydrateCharacter(introGoat, blenderTemplates.goat, 'goat');
  obstacles.forEach(obstacle => {
    if (obstacle.userData.type === 'cow') hydrateCharacter(obstacle, blenderTemplates.cow, 'cow');
    if (obstacle.userData.type === 'goat') hydrateCharacter(obstacle, blenderTemplates.goat, 'goat');
  });
  const buildings = [];
  const townProps = [];
  scene.traverse(node => {
    if (node.userData.buildingSpec) buildings.push(node);
    if (node.userData.townProp) townProps.push(node);
  });
  buildings.forEach(applyBlenderBuilding);
  townProps.forEach(applyBlenderTownProp);
  lastEnvironmentLightLevel = -1;
  setGhost(selectedType);
  calmCat();
  document.documentElement.dataset.models = 'blender';
}
loadProductionBlenderAssets().catch(error => {
  console.warn('Blender assets could not be loaded; procedural fallback remains active.', error);
});

function setPointerRay(event) {
  const rect = canvas.getBoundingClientRect();
  pointer.x = ((event.clientX - rect.left) / rect.width) * 2 - 1;
  pointer.y = -((event.clientY - rect.top) / rect.height) * 2 + 1;
  raycaster.setFromCamera(pointer, camera);
}

function hitTestCat() {
  if (!cat.visible || !cat.userData.pokeTargets?.length) return null;
  const proxyHit = raycaster.intersectObjects(cat.userData.pokeTargets, false)[0];
  const visibleParts = [cat.userData.head,cat.userData.body,cat.userData.belly,cat.userData.maskL,cat.userData.maskR,cat.userData.cheekL,cat.userData.cheekR].filter(Boolean);
  const surfaceHit = raycaster.intersectObjects(visibleParts, true)[0];
  if (!proxyHit && !surfaceHit) return null;
  // A proxy hidden behind the body should not make the back of the head count as a cheek.
  if (proxyHit && (!surfaceHit || proxyHit.distance <= surfaceHit.distance + .24)) {
    return { zone: proxyHit.object.userData.pokeZone, hit: proxyHit, catHit: true };
  }
  let zone = null;
  if (surfaceHit) {
    const localPoint = cat.userData.model.worldToLocal(surfaceHit.point.clone());
    const bodyPart = surfaceHit.object === cat.userData.belly || surfaceHit.object === cat.userData.body || localPoint.y < 1.42;
    // A tap from behind still counts: the dedicated touch camera immediately
    // swings around so the player sees the cheek or belly response they caused.
    zone = bodyPart ? 'belly' : localPoint.x < 0 ? 'cheekL' : 'cheekR';
  }
  return { zone, hit: surfaceHit, catHit: true };
}

function updatePointer(event) {
  if (catAction || directPokeAction) {
    ghost.visible = false;
    return false;
  }
  setPointerRay(event);
  const catHit = hitTestCat();
  app.classList.toggle('is-cat-hover', Boolean(catHit?.zone));
  if (catHit) { ghost.visible = false; return false; }
  const hit = raycaster.intersectObjects(road?.userData?.surfaces || [], false)[0];
  if (!hit) { ghost.visible = false; placementProjection = null; return false; }
  groundPoint.copy(hit.point);
  placementProjection = projectPointToRoute(groundPoint, activeRoute);
  const routeAhead = placementProjection?.along - routeState.distance;
  if (placementProjection && routeAhead > 1.2 && routeAhead < 6.4 && Math.abs(placementProjection.lateral) < activeRoute.streetWidth * .62) {
    groundPoint.copy(placementProjection.point);
    placementProjection = projectPointToRoute(groundPoint, activeRoute);
  }
  groundPoint.x = Math.round(groundPoint.x * 4) / 4;
  groundPoint.z = Math.round(groundPoint.z * 4) / 4;
  ghost.position.set(groundPoint.x, .02, groundPoint.z);
  if (placementProjection) ghost.rotation.y = placementProjection.yaw + Math.PI;
  ghost.visible = phase === 'playing' && isValidPlacement(groundPoint, false);
  return true;
}

function isValidPlacement(point, announce = true) {
  const projection = projectPointToRoute(point, activeRoute);
  const routeAhead = projection ? projection.along - routeState.distance : -Infinity;
  const aheadOfCat = routeAhead > 1.45 && routeAhead < activeRoute.totalLength - routeState.distance - .35;
  const nearCorner = Boolean(projection && activeRoute.segments.slice(0, -1)
    .some(segment => Math.abs(projection.along - segment.endDistance) < 1.25));
  const withinRoad = Boolean(projection && Math.abs(projection.lateral) < activeRoute.streetWidth * .5 - ghost.userData.radius * .38);
  const hasSpace = obstacles.every(o => Math.hypot(point.x - o.position.x, point.z - o.position.z) > o.userData.radius + ghost.userData.radius + .18);
  const available = stocks[selectedType] > 0;
  const valid = aheadOfCat && withinRoad && !nearCorner && hasSpace && available;
  if (!valid && announce) {
    if (!available) showToast('もう使い切ったみたい');
    else if (!aheadOfCat) showToast('こむぎの前に置いてね');
    else if (nearCorner) showToast('曲がり角から少し離してね');
    else if (!hasSpace) showToast('もう少し離して置こう');
    else showToast('道の上に置いてね');
  }
  return valid;
}

function placeSelected() {
  if (phase !== 'playing' || !isValidPlacement(groundPoint)) return;
  const projection = projectPointToRoute(groundPoint, activeRoute);
  const obstacle = createObstacle(selectedType);
  obstacle.position.set(groundPoint.x, .02, groundPoint.z);
  obstacle.rotation.y = projection.yaw + Math.PI;
  obstacle.scale.multiplyScalar(.01);
  obstacle.userData.spawn = 0;
  obstacle.userData.placedAt = elapsed;
  obstacle.userData.baseScale = selectedType === 'cow' ? .78 : selectedType === 'goat' ? .76 : 1;
  obstacle.userData.baseY = obstacle.position.y;
  obstacle.userData.pathDistance = projection.along;
  obstacle.userData.pathLateral = projection.lateral;
  obstacle.userData.pathYaw = projection.yaw + Math.PI;
  addBlobShadow(obstacle, obstacle.userData.radius * .85);
  scene.add(obstacle);
  obstacles.push(obstacle);
  if (Number.isFinite(stocks[selectedType])) stocks[selectedType]--;
  updateStockUI();
  playSound('place');
  if (firstPlacement) {
    firstPlacement = false;
    placementHint.style.opacity = '0';
  }
  ghost.visible = false;
}

function selectItem(type) {
  if (stocks[type] <= 0) { showToast('もう使い切ったみたい'); return; }
  selectedType = type;
  document.querySelectorAll('.item-card').forEach(el => el.classList.toggle('is-selected', el.dataset.item === type));
  setGhost(type);
  playSound('select');
}

function updateStockUI() {
  Object.entries(stocks).forEach(([type, count]) => {
    const stock = document.querySelector(`[data-stock="${type}"]`);
    stock.textContent = Number.isFinite(count) ? count : '∞';
    document.querySelector(`[data-item="${type}"]`).classList.toggle('is-empty', count <= 0);
  });
}

function showToast(message) {
  toast.textContent = message;
  toast.classList.add('is-visible');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.remove('is-visible'), 1100);
}

function showSpeech(message) {
  speechText.textContent = message;
  speech.classList.remove('is-visible');
  requestAnimationFrame(() => speech.classList.add('is-visible'));
  clearTimeout(speechTimer);
  speechTimer = setTimeout(() => speech.classList.remove('is-visible'), 1300);
}

function setCatExpression(expression = 'neutral', intensity = 1) {
  const u = cat.userData;
  const angry = THREE.MathUtils.clamp(intensity, 0, 1.6);
  const moodRatio = THREE.MathUtils.clamp(catMood / 100, 0, 1);
  const animatedParts = ['eyeL','eyeR','cheekL','cheekR','maskL','maskR','leftEar','rightEar','innerL','innerR','browL','browR','pout'];
  animatedParts.forEach(name => restorePart(u, name));
  const scaleFromRest = (name, x, y, z) => {
    const rest = u.rest?.[name]?.scale;
    if (rest) u[name].scale.set(rest.x * x, rest.y * y, rest.z * z);
  };
  u.eyeL.visible = u.eyeR.visible = true;
  const sparkly = expression === 'surprised' || (expression === 'angry' && catMood >= 60);
  u.eyeSparkL.visible = u.eyeSparkR.visible = sparkly;
  u.eyeSparkL2.visible = u.eyeSparkR2.visible = expression === 'surprised';
  u.mouthL.visible = u.mouthR.visible = expression === 'neutral' || expression === 'surprised';
  u.pout.visible = expression === 'angry' || expression === 'impact';
  u.frustrationDropL.visible = u.frustrationDropR.visible = false;
  u.huffCloud.visible = false;

  if (expression === 'surprised') {
    scaleFromRest('eyeL', 1.18, 1.5, 1); scaleFromRest('eyeR', 1.18, 1.5, 1);
    u.browL.position.y += .1; u.browR.position.y += .1;
    u.browL.rotation.z *= .45; u.browR.rotation.z *= .45;
    u.leftEar.rotation.z -= .14; u.rightEar.rotation.z += .14;
  } else if (expression === 'impact') {
    scaleFromRest('eyeL', 1.08, .18, 1); scaleFromRest('eyeR', 1.08, .18, 1);
    u.browL.rotation.z += Math.sign(u.browL.rotation.z || 1) * .33;
    u.browR.rotation.z += Math.sign(u.browR.rotation.z || -1) * .33;
    scaleFromRest('pout', 1.3, .72, 1);
    u.leftEar.rotation.z += .58; u.rightEar.rotation.z -= .58;
    u.innerL.rotation.z += .58; u.innerR.rotation.z -= .58;
    u.frustrationDropL.visible = u.frustrationDropR.visible = catMood >= 64;
  } else if (expression === 'angry') {
    const eyeSquint = Math.max(.54, .88 - angry * .14);
    scaleFromRest('eyeL', 1.02, eyeSquint, 1); scaleFromRest('eyeR', 1.02, eyeSquint, 1);
    u.browL.rotation.z += Math.sign(u.browL.rotation.z || 1) * (.1 + angry * .09);
    u.browR.rotation.z += Math.sign(u.browR.rotation.z || -1) * (.1 + angry * .09);
    u.browL.position.y -= .045; u.browR.position.y -= .045;
    const cheekPuff = 1.42 + angry * .18 + moodRatio * .62;
    scaleFromRest('cheekL', cheekPuff, 1.3 + moodRatio * .35, 1.12); scaleFromRest('cheekR', cheekPuff, 1.3 + moodRatio * .35, 1.12);
    scaleFromRest('maskL', 1.04 + angry * .025, 1.04 + angry * .02, 1.04); scaleFromRest('maskR', 1.04 + angry * .025, 1.04 + angry * .02, 1.04);
    scaleFromRest('pout', 1 + angry * .28, .82, 1);
    u.leftEar.rotation.z += .38 + angry * .1; u.rightEar.rotation.z -= .38 + angry * .1;
    u.innerL.rotation.z += .38 + angry * .1; u.innerR.rotation.z -= .38 + angry * .1;
    const expressiveAction = Boolean(catAction || directPokeAction?.chain >= 3);
    u.huffCloud.visible = expressiveAction && catMood >= 31;
    u.frustrationDropL.visible = u.frustrationDropR.visible = expressiveAction && catMood >= 64;
  } else {
    scaleFromRest('eyeL', 1, .92, 1); scaleFromRest('eyeR', 1, .92, 1);
    scaleFromRest('pout', 1, .8, 1);
  }
}

function calmCat() {
  cat.userData.angry = catMood / 100;
  setCatExpression(catMood > 24 ? 'angry' : 'neutral', Math.max(.25, catMood / 70));
}

const REACTION_DATA = {
  cone: { duration: 3.6, name: 'コーンに、むっ', word: 'こてん！', mood: 17, lines: ['むっ…', 'そこ、どいて…', 'またコーン…！'] },
  box: { duration: 4.2, name: 'おでこ、こつん', word: 'こつん！', mood: 25, lines: ['びっくりした…！', 'むぅぅ…！', 'この箱ぉ…！'] },
  cow: { duration: 5.4, name: 'ほっぺ、むぎゅ', word: 'むぎゅ〜', mood: 33, lines: ['むぎゅ…！', 'そこ、どいてぇ…！', 'ほっぺがぁ…'] },
  goat: { duration: 5.8, name: 'もふじい、強し', word: 'こんっ！', mood: 40, lines: ['ぜったい動いて…！', 'もふじい〜〜！', 'きいてる…？'] }
};

const CUTE_UNLOCKS = [
  { at: 30, label: 'ほっぺ赤面 解放！', bonus: 30, color: '#f39a89' },
  { at: 60, label: 'うるうるむぅ 解放！', bonus: 60, color: '#9ed7df' },
  { at: 90, label: '限界ぷくぷく 解放！', bonus: 90, color: '#f5bd62' }
];

function updateMoodTierUI() {
  moodTierEls.forEach(element => element.classList.toggle('is-unlocked', catMood >= Number(element.dataset.moodTier)));
}

function updateIrritationUI() {
  meterFill.style.width = `${Math.max(7, catMood)}%`;
  missionCount.textContent = String(Math.min(3, hits + directPokes));
  muuLabel.textContent = catMood > 91 ? 'むぅ限界！' : catMood > 64 ? 'ほっぺ限界' : catMood > 30 ? 'かなりむすっ' : catMood > 0 ? 'ちょっとむっ' : 'まだごきげん';
}

function applyMood(delta) {
  const previousMood = catMood;
  catMood = Math.min(100, catMood + delta);
  updateMoodTierUI();
  updateIrritationUI();
  announceCuteUnlock(previousMood, catMood);
}

function announceCuteUnlock(before, after) {
  const unlocked = CUTE_UNLOCKS.find(tier => before < tier.at && after >= tier.at);
  if (!unlocked) return;
  score += unlocked.bonus;
  reactionName.textContent = `${unlocked.label} +${unlocked.bonus}`;
  setTimeout(() => showToast(unlocked.label), 260);
  setTimeout(() => spawnCuteBurst(unlocked.color, 18), 160);
  sound.sfx('boop');
}

function registerHit(obstacle) {
  if (catAction || directPokeAction) return;
  ghost.visible = false;
  catAnticipation = 0;
  const data = REACTION_DATA[obstacle.userData.type] || REACTION_DATA.cone;
  obstacle.userData.hit = true;
  obstacle.userData.bump = 1;
  hits++;
  combo = elapsed - lastHitAt < 6.4 ? Math.min(combo + 1, 9) : 1;
  maxCombo = Math.max(maxCombo, combo);
  lastHitAt = elapsed;
  const quick = elapsed - (obstacle.userData.placedAt ?? -99) < 3.25;
  const base = obstacle.userData.value || 18;
  score += Math.round(base * combo * (quick ? 1.5 : 1));
  const previousMood = catMood;
  catMood = Math.min(100, catMood + data.mood);
  updateMoodTierUI();
  catStopTimer = data.duration;
  cameraShake = obstacle.userData.type === 'cow' ? .48 : .32;
  cameraReaction = data.duration + .45;
  cameraReactionLength = cameraReaction;
  const routeFrame = sampleRouteAtDistance(activeRoute, routeState.distance);
  cameraSide = (obstacle.userData.pathLateral ?? 0) >= routeState.lateral ? -1 : 1;
  // Cut directly to the reaction setup. A lerp from the rear tracking camera
  // crosses through the obstacle and briefly hides the face at the best moment.
  const reactionMobile = compactViewport;
  const reactionSideDistance = reactionMobile ? 3.65 : 4.25;
  const reactionBackDistance = reactionMobile ? 5 : 5.6;
  camera.position.copy(cat.position)
    .addScaledVector(routeFrame.normal, cameraSide * reactionSideDistance)
    .addScaledVector(routeFrame.tangent, -reactionBackDistance);
  camera.position.y = reactionMobile ? 3.55 : 3.85;
  cameraLook.copy(cat.position).addScaledVector(routeFrame.normal, -cameraSide * .08); cameraLook.y = 1.82;
  camera.lookAt(cameraLook);
  boopsRemaining = 3;
  catAction = {
    type: obstacle.userData.type, obstacle, data, time: 0, duration: data.duration,
    basePosition: cat.position.clone(), baseYaw: cat.rotation.y,
    tangent: routeFrame.tangent.clone(), normal: routeFrame.normal.clone(),
    boopPulse: 0, variant: (hits + Math.floor(elapsed)) % 3
  };
  cat.userData.angry = Math.min(1.6, .8 + hits * .11);
  setCatExpression('impact', cat.userData.angry);
  app.classList.add('is-reaction', 'is-impact');
  setTimeout(() => app.classList.remove('is-impact'), 150);
  reactionName.textContent = quick ? `JUST！ ${data.name}` : data.name;
  announceCuteUnlock(previousMood, catMood);
  boopRemain.textContent = '×3';
  reactionPanel.hidden = false;
  showSpeech(data.lines[Math.floor(Math.random() * data.lines.length)]);
  meterFill.style.width = `${Math.max(7, catMood)}%`;
  updateIrritationUI();
  comboCount.textContent = combo;
  comboLabel.classList.toggle('is-visible', combo > 1);
  liveScore.textContent = String(score).padStart(4, '0');
  sound.sfx('impact', obstacle.userData.type === 'cow' ? 1.2 : 1);
  sound.voice('cat', catMood);
  if (obstacle.userData.type === 'cow' || obstacle.userData.type === 'goat') setTimeout(() => sound.voice(obstacle.userData.type), 180);
  const vibrationPatterns = { cone: [18,24,24], box: [36,28,48], cow: [22,18,22,18,46], goat: [14,32,14,32,58] };
  navigator.vibrate?.(vibrationPatterns[obstacle.userData.type] || vibrationPatterns.cone);
  createReactionBurst(quick ? 'JUST むぅ！' : data.word, quick ? '#ef7658' : '#e66f55');
  spawnCuteBurst(obstacle.userData.type === 'cow' ? '#f29188' : '#f4b85d', 11);
}

function boopCat() {
  if (!catAction || boopsRemaining <= 0 || phase !== 'playing') return;
  boopsRemaining--;
  totalBoops++;
  catAction.boopPulse = 1;
  catAction.duration += .16;
  catStopTimer += .16;
  cameraReaction = Math.max(cameraReaction, .75);
  score += 10 * combo;
  applyMood(3);
  liveScore.textContent = String(score).padStart(4, '0');
  meterFill.style.width = `${Math.max(7, catMood)}%`;
  boopRemain.textContent = `×${boopsRemaining}`;
  showSpeech(boopsRemaining === 0 ? 'も〜〜っ！！' : ['むにっ…！', 'やめてぇ…', 'むぅ！'][boopsRemaining - 1]);
  sound.sfx('boop');
  if (boopsRemaining === 0) sound.voice('cat', catMood + 25);
  navigator.vibrate?.(18);
  createReactionBurst('ぷにっ', '#f08e76');
  spawnCuteBurst('#f59a88', 6);
}

function updatePokeEnergyUI() {
  pokeChargeEls.forEach((element, index) => element.classList.toggle('is-ready', index < pokeCharges));
}

function showTouchRipple(event, label, belly = false) {
  if (!event) return;
  const ripple = document.createElement('span');
  ripple.className = `touch-ripple${belly ? ' is-belly' : ''}`;
  ripple.textContent = label;
  ripple.style.left = `${event.clientX}px`; ripple.style.top = `${event.clientY}px`;
  app.appendChild(ripple);
  setTimeout(() => ripple.remove(), 760);
}

function startDirectPoke(zone, event) {
  if (phase !== 'playing' || catAction || directPokeAction || !zone) return false;
  if (pokeCharges <= 0 || pokeLockout > 0) {
    showToast(pokeLockout > 0 ? 'こむぎが警戒中…！' : 'ぷに力をちょっと回復中');
    sound.sfx('select');
    return true;
  }
  const belly = zone === 'belly';
  const side = zone === 'cheekL' ? -1 : zone === 'cheekR' ? 1 : 0;
  pokeChain = elapsed - lastPokeAt < 1.15 ? Math.min(3, pokeChain + 1) : 1;
  lastPokeAt = elapsed;
  pokeCharges--; pokeRecharge = 0;
  if (pokeChain >= 3) pokeLockout = 2;
  directPokes++; totalBoops++;
  const multiplier = [1,1,1.25,1.5][pokeChain];
  score += Math.round((belly ? 10 : 7) * multiplier);
  applyMood(belly ? 5 : 3);
  liveScore.textContent = String(score).padStart(4, '0');
  meterFill.style.width = `${Math.max(7, catMood)}%`;
  touchCountLabel.textContent = `×${directPokes}`;
  updatePokeEnergyUI();
  const frame = sampleRouteAtDistance(activeRoute, routeState.distance);
  directPokeAction = {
    zone, side, belly, chain: pokeChain, time: 0,
    duration: pokeChain >= 3 ? 1.16 : belly ? 1.02 : .78,
    basePosition: cat.position.clone(), baseYaw: cat.rotation.y,
    tangent: frame.tangent.clone(), normal: frame.normal.clone()
  };
  cameraCutPending = true;
  app.classList.add('is-poke-reaction');
  directTouchHint.classList.add('is-hidden'); pokeTutorial = false;
  showSpeech(pokeChain >= 3 ? 'も〜っ！' : belly ? ['おなかぁ…！','ぽよん禁止…！'][directPokes % 2] : side < 0 ? '左ほっぺぇ…！' : '右ほっぺぇ…！');
  showTouchRipple(event, belly ? 'ぽよんっ' : 'ぷにっ', belly);
  createReactionBurst(pokeChain >= 3 ? 'も〜っ！' : belly ? 'ぽよん！' : 'ぷにっ', belly ? '#f2b45f' : '#f08e76');
  spawnCuteBurst(belly ? '#f5c56b' : '#f59a88', pokeChain >= 3 ? 12 : 7);
  sound.sfx(belly ? 'bellyPoke' : 'cheekPoke');
  // Keep the vocal protest as an escalation beat: a chirp on the first touch,
  // then the full complaint only after the third consecutive poke.
  if (pokeChain === 1 || pokeChain >= 3) sound.voice('cat', catMood + pokeChain * 7);
  navigator.vibrate?.(pokeChain >= 3 ? [12,16,30] : belly ? [16,18,16] : 10);
  return true;
}

function updateDirectPokeAction(dt) {
  if (!directPokeAction) return false;
  const action = directPokeAction;
  const u = cat.userData;
  action.time += dt;
  const progress = THREE.MathUtils.clamp(action.time / action.duration, 0, 1);
  const pulse = Math.sin(progress * Math.PI);
  ['body','belly','head','cheekL','cheekR','maskL','maskR','armL','armR','leftEar','rightEar','innerL','innerR'].forEach(name => restorePart(u,name));
  cat.position.copy(action.basePosition); cat.position.y = 0; cat.rotation.set(0,action.baseYaw,0);
  u.model.position.set(0,0,0); u.model.rotation.set(0,0,0); u.model.scale.set(1,1,1);

  if (action.belly) {
    setCatExpression(progress < .3 ? 'surprised' : 'angry', .75 + catMood / 110);
    const bodyRest = u.rest.body.scale; const bellyRest = u.rest.belly.scale;
    const wobble = Math.sin(progress * Math.PI * 4) * (1-progress) * .055;
    u.body.scale.set(bodyRest.x * (1 + pulse * .1), bodyRest.y * (1 - pulse * .08), bodyRest.z * (1 + pulse * .06));
    u.belly.scale.set(bellyRest.x * (1 + pulse * .22), bellyRest.y * (1 - pulse * .18), bellyRest.z * (1 + pulse * .28));
    u.model.rotation.z = wobble;
    cat.position.y = Math.sin(Math.min(1,progress*2.7)*Math.PI) * .12;
    u.armL.rotation.z = u.rest.armL.rotation.z - pulse * .58;
    u.armR.rotation.z = u.rest.armR.rotation.z + pulse * .58;
  } else {
    setCatExpression(progress < .24 ? 'surprised' : 'angry', .7 + catMood / 120);
    const cheekName = action.side < 0 ? 'cheekL' : 'cheekR';
    const maskName = action.side < 0 ? 'maskL' : 'maskR';
    const cheekRest = u.rest[cheekName].scale;
    u[cheekName].scale.set(cheekRest.x * (1 + pulse * .9), cheekRest.y * (1 + pulse * .48), cheekRest.z * (1 + pulse * .25));
    u[maskName].position.x += -action.side * pulse * .055;
    u.head.rotation.z = -action.side * pulse * .14;
    const earName = action.side < 0 ? 'leftEar' : 'rightEar';
    u[earName].rotation.z += action.side * pulse * .32;
    cat.position.addScaledVector(action.normal, -action.side * pulse * .055);
  }
  if (action.chain >= 3) {
    const stomp = Math.max(0,Math.sin(progress*Math.PI*5));
    cat.position.y += stomp * .07;
    u.cheekL.scale.x *= 1 + pulse * .25; u.cheekR.scale.x *= 1 + pulse * .25;
  }

  if (progress >= 1) {
    ['body','belly','head','cheekL','cheekR','maskL','maskR','armL','armR','leftEar','rightEar','innerL','innerR'].forEach(name => restorePart(u,name));
    cat.position.copy(action.basePosition); cat.position.y = 0; cat.rotation.y = action.baseYaw;
    u.model.position.set(0,0,0); u.model.rotation.set(0,0,0); u.model.scale.set(1,1,1);
    directPokeAction = null; cameraCutPending = true; app.classList.remove('is-poke-reaction'); calmCat();
  }
  return true;
}

function createReactionBurst(word, color = '#e56f51') {
  const div = document.createElement('div');
  div.textContent = word;
  Object.assign(div.style, {
    position: 'absolute', zIndex: 17, left: `${46 + Math.random() * 8}%`, top: '44%', color,
    fontFamily: "'Kiwi Maru', serif", fontSize: 'clamp(23px, 4vw, 46px)', fontWeight: '500',
    pointerEvents: 'none', textShadow: '0 3px 0 #fff5e3, 0 7px 18px rgba(82,50,35,.22)',
    transform: `translate(-50%,-50%) rotate(${Math.random() * 10 - 5}deg) scale(.55)`,
    transition: 'all .9s cubic-bezier(.16,.9,.25,1.25)', opacity: '1'
  });
  app.appendChild(div);
  requestAnimationFrame(() => {
    div.style.top = '30%'; div.style.opacity = '0';
    div.style.transform = `translate(-50%,-50%) rotate(${Math.random() * 14 - 7}deg) scale(1.4)`;
  });
  setTimeout(() => div.remove(), 940);
}

function spawnCuteBurst(color, count) {
  for (let i = 0; i < count; i++) {
    const material = new THREE.MeshBasicMaterial({ color: i % 3 === 0 ? '#fff1c8' : color, transparent: true, opacity: .95 });
    const particle = mesh(geo.sphereLow, material, [cat.position.x, 1.6 + Math.random() * .8, cat.position.z - .2], [.055, .055, .055], null, false);
    scene.add(particle);
    particles.push({ mesh: particle, life: .65 + Math.random() * .45, maxLife: 1.1, velocity: new THREE.Vector3((Math.random() - .5) * 2.3, 1.2 + Math.random() * 1.5, (Math.random() - .5) * 1.6) });
  }
}

function updateParticles(dt) {
  for (let i = particles.length - 1; i >= 0; i--) {
    const particle = particles[i];
    particle.life -= dt;
    particle.velocity.y -= dt * 2.1;
    particle.mesh.position.addScaledVector(particle.velocity, dt);
    particle.mesh.rotation.x += dt * 7;
    const ratio = Math.max(0, particle.life / particle.maxLife);
    particle.mesh.material.opacity = ratio;
    particle.mesh.scale.setScalar(.5 + ratio);
    if (particle.life <= 0) { scene.remove(particle.mesh); particle.mesh.material.dispose(); particles.splice(i, 1); }
  }
}

function playSound(type) {
  sound.sfx(type === 'bump' ? 'impact' : type);
}

function resetGame(advanceStage = false) {
  obstacles.forEach(o => scene.remove(o));
  obstacles = [];
  loadStage(advanceStage ? stageIndex + 1 : stageIndex);
  particles.forEach(p => { scene.remove(p.mesh); p.mesh.material.dispose(); });
  particles.length = 0;
  Object.assign(stocks, { cone: Infinity, box: 4, cow: 2, goat: 1 });
  selectedType = 'cone';
  document.querySelectorAll('.item-card').forEach(el => el.classList.toggle('is-selected', el.dataset.item === 'cone'));
  updateStockUI();
  setGhost('cone');
  elapsed = 0; score = 0; hits = 0; combo = 1; maxCombo = 1; lastHitAt = -99; catStopTimer = 0; catMood = 0;
  catAction = null; cameraReaction = 0; boopsRemaining = 0; totalBoops = 0; goalOrbit = 0; lastStepSign = 0;
  directPokeAction = null; pokeCharges = 3; pokeRecharge = 0; pokeChain = 0; lastPokeAt = -99; pokeLockout = 0; directPokes = 0; pokeTutorial = true;
  cameraMode = 0; cameraModeTimer = 0; cameraModeDuration = 3.6 + stageIndex * .25; cameraCutPending = true; catAnticipation = 0;
  app.classList.remove('is-reaction', 'is-impact', 'is-poke-reaction', 'is-cat-hover'); reactionPanel.hidden = true;
  clearTimeout(speechTimer); speech.classList.remove('is-visible'); speechText.textContent = 'むっ…';
  clearTimeout(toastTimer); toast.classList.remove('is-visible'); toast.textContent = '';
  firstPlacement = true; placementHint.style.opacity = '1';
  directTouchHint.classList.remove('is-hidden');
  meterFill.style.width = '7%'; missionCount.textContent = '0'; comboCount.textContent = '1'; comboLabel.classList.remove('is-visible');
  updateMoodTierUI();
  muuLabel.textContent = 'まだごきげん';
  liveScore.textContent = '0000';
  touchCountLabel.textContent = '×0'; updatePokeEnergyUI();
  routeState.distance = 0; routeState.lateral = 0; routeState.segmentIndex = 0;
  const startFrame = sampleRouteAtDistance(activeRoute, 0);
  catRouteDirection.copy(startFrame.tangent); catRouteNormal.copy(startFrame.normal);
  cat.position.copy(startFrame.position); cat.rotation.set(0, startFrame.yaw, 0); cat.scale.setScalar(cat.userData.baseScale); cat.userData.model.scale.set(1, 1, 1); cat.visible = true; calmCat();
  destinationDistance.textContent = `${Math.ceil(activeRoute.totalLength)}m`;
  introCow.visible = false; introGoat.visible = false;
  phase = 'playing';
  resultScreen.hidden = true;
  pauseScreen.hidden = true;
}

function startGame() {
  app.classList.remove('is-intro');
  startScreen.classList.add('is-hidden');
  resetGame();
  sound.start();
  playSound('select');
}

function showIntro() {
  phase = 'intro';
  catAction = null; directPokeAction = null; catStopTimer = 0; cameraReaction = 0;
  cameraCutPending = true;
  Object.keys(cat.userData.rest || {}).forEach(name => restorePart(cat.userData, name));
  cat.userData.model.position.set(0,0,0); cat.userData.model.rotation.set(0,0,0); cat.userData.model.scale.set(1,1,1);
  catMood = 0; calmCat();
  app.classList.add('is-intro'); app.classList.remove('is-reaction', 'is-impact', 'is-poke-reaction', 'is-cat-hover');
  reactionPanel.hidden = true;
  resultScreen.hidden = true; pauseScreen.hidden = true;
  startScreen.classList.remove('is-hidden');
  cat.position.set(0, 0, 2.6); introCow.position.set(1.75, 0, 3.1); introGoat.position.set(-1.85, 0, 3.25);
  cat.rotation.y = Math.PI + .24; introCow.rotation.y = Math.PI + .3; introGoat.rotation.y = Math.PI + .16;
  cat.visible = true; introCow.visible = true; introGoat.visible = true;
  obstacles.forEach(o => scene.remove(o)); obstacles = [];
  ghost.visible = false;
}

function finishGame() {
  if (phase !== 'playing') return;
  phase = 'result'; ghost.visible = false;
  cameraCutPending = true;
  goalOrbit = 1;
  reactionPanel.hidden = true;
  app.classList.remove('is-reaction', 'is-impact');
  sound.sfx('goal');
  document.querySelector('#resultScore').textContent = score;
  document.querySelector('#resultBlocks').textContent = hits;
  document.querySelector('#resultCombo').textContent = `×${maxCombo}`;
  document.querySelector('#resultBoops').textContent = totalBoops;
  const irritationCount = hits + directPokes;
  document.querySelector('#resultTitle').textContent = irritationCount >= 6 ? 'むぅ〜〜っ！' : irritationCount >= 3 ? 'むぅっ！' : 'すたすた♪';
  const arrival = STAGE_THEMES[stageIndex].destination;
  document.querySelector('#resultMessage').textContent = irritationCount >= 6 ? 'こむぎは、ほっぺをふくらませている。' : irritationCount >= 3 ? 'ちょっと怒った顔も、かわいい。' : `こむぎはごきげんで${arrival}についた。`;
  setTimeout(() => { resultScreen.hidden = false; }, 650);
}

function togglePause(force) {
  if (!['playing', 'paused'].includes(phase)) return;
  const pause = force ?? phase === 'playing';
  phase = pause ? 'paused' : 'playing';
  pauseScreen.hidden = !pause;
  document.querySelector('#pauseIcon').textContent = pause ? '▶' : 'Ⅱ';
}

function animateCharacter(group, t, active = true) {
  if (!group.visible) return;
  const u = group.userData;
  const catBusy = group === cat && Boolean(catAction || directPokeAction);
  const idle = Math.sin(t * 2.2 + group.position.x);
  if (u.model && !catBusy) u.model.scale.set(1 - idle * .006, 1 + idle * .009, 1 - idle * .006);
  if (u.head && !catBusy) u.head.rotation.z = idle * .025;
  if (u.armL && !catBusy) u.armL.rotation.x = Math.sin(t * 2.1) * .08;
  if (u.armR && !catBusy) u.armR.rotation.x = -Math.sin(t * 2.1) * .08;
  if (u.tailPivot && !catBusy) u.tailPivot.rotation.z = Math.sin(t * (3.2 + catMood * .035)) * (.12 + catMood * .002);
  if (u.type === 'cat' && !catBusy) {
    const blinkPhase = (t + group.id * .17) % 4.9;
    const eyesOpen = blinkPhase > .14;
    u.eyeL.visible = u.eyeR.visible = eyesOpen;
    if (catAnticipation > .22) {
      u.leftEar.rotation.z += Math.sin(t * 9) * .025;
      u.rightEar.rotation.z -= Math.sin(t * 9) * .025;
    }
  }
  const isReactingObstacle = catAction?.obstacle === group;
  if (u.type === 'cow' && !isReactingObstacle) {
    const jiggle = Math.sin(t * 2.4 + group.position.x) * .018;
    const bodyRest = u.rest?.body?.scale || new THREE.Vector3(1.18,1.24,.92);
    u.body.scale.set(bodyRest.x + jiggle, bodyRest.y - jiggle, bodyRest.z + jiggle * .4);
    u.earL.rotation.z = -.55 + idle * .035; u.earR.rotation.z = .55 - idle * .035;
  }
  if (u.type === 'goat' && !isReactingObstacle && u.cane) {
    u.cane.position.y = (u.caneBaseY ?? .82) + Math.max(0, Math.sin(t * 2.1)) * .025;
    u.beard.rotation.z = Math.sin(t * 1.7) * .018;
  }
}

function updateCatAction(dt) {
  if (!catAction) return false;
  const action = catAction;
  const u = cat.userData;
  action.time += dt;
  action.boopPulse = Math.max(0, action.boopPulse - dt * 4.8);
  const progress = THREE.MathUtils.clamp(action.time / action.duration, 0, 1);
  const impactEnd = .11;
  const recoilEnd = .27;
  const angryStart = .31;
  const baseScale = u.baseScale;

  cat.position.copy(action.basePosition);
  cat.position.y = 0;
  cat.rotation.x = 0; cat.rotation.y = action.baseYaw; cat.rotation.z = 0;
  cat.scale.setScalar(baseScale);
  u.model.position.set(0, 0, 0);
  u.model.rotation.set(0, 0, 0);
  u.model.scale.set(1, 1, 1);

  if (progress < impactEnd) {
    const p = progress / impactEnd;
    const squash = Math.sin(p * Math.PI);
    u.model.scale.set(1 + squash * .24, 1 - squash * .2, 1 + squash * .11);
    u.model.position.z = squash * .08;
    setCatExpression('impact', u.angry);
  } else if (progress < recoilEnd) {
    const p = (progress - impactEnd) / (recoilEnd - impactEnd);
    const hop = Math.sin(p * Math.PI);
    cat.position.copy(action.basePosition).addScaledVector(action.tangent, -hop * .34);
    cat.position.y = hop * .24;
    u.model.rotation.x = hop * -.08;
    u.model.scale.set(1 - hop * .06, 1 + hop * .09, 1 - hop * .04);
    setCatExpression(p < .55 ? 'impact' : 'surprised', u.angry);
  } else {
    const p = (progress - recoilEnd) / (1 - recoilEnd);
    cat.position.copy(action.basePosition).addScaledVector(action.tangent, -.18);
    const rhythm = action.variant === 2 ? 8 : action.type === 'goat' ? 7 : 5;
    const stomp = Math.max(0, Math.sin(p * Math.PI * rhythm));
    cat.position.y = stomp * .045;
    cat.rotation.z = Math.sin(action.time * 22) * .018 * (1 - p);
    u.head.rotation.z = Math.sin(action.time * 9) * .055 * (1 - p * .5);
    u.tailPivot.rotation.z = Math.sin(action.time * 16) * .36;
    u.armL.rotation.z = -.48 - Math.sin(action.time * 11) * .16;
    u.armR.rotation.z = .48 + Math.sin(action.time * 11) * .16;
    // After the bump, Komugi turns back only to confront the player who placed
    // the obstacle. Walking direction stays natural; the face reveal is earned.
    const confront = THREE.MathUtils.smoothstep(progress, recoilEnd, angryStart + .1);
    u.model.rotation.y = -cameraSide * 2.42 * confront;
    u.head.rotation.y = cameraSide * .12 * confront;
    if (action.variant === 1) {
      u.model.rotation.y += Math.sin(p * Math.PI) * cameraSide * .16;
    } else if (action.variant === 2) {
      cat.position.y += Math.pow(Math.max(0, Math.sin(p * Math.PI * 4)), 2) * .07;
      u.armL.rotation.z -= .25; u.armR.rotation.z += .25;
    }
    setCatExpression(progress < angryStart ? 'surprised' : 'angry', u.angry + catMood / 130);
  }

  if (u.huffCloud.visible) {
    const huffPulse = .82 + Math.sin(action.time * 9) * .18;
    u.huffCloud.position.x = .18 + Math.sin(action.time * 5.5) * .035;
    u.huffCloud.position.y = 1.6 + Math.sin(action.time * 7) * .025;
    u.huffCloud.scale.setScalar(huffPulse);
  } else {
    u.huffCloud.position.set(.18, 1.6, -.94);
    u.huffCloud.scale.setScalar(1);
  }
  if (u.frustrationDropL.visible) {
    const tearBob = Math.sin(action.time * 10) * .025;
    u.frustrationDropL.position.y = 1.99 + tearBob;
    u.frustrationDropR.position.y = 1.99 - tearBob;
  }

  if (action.type === 'cow' && progress > .34 && progress < .74) {
    const squeeze = Math.sin(((progress - .34) / .4) * Math.PI);
    u.model.scale.x *= 1 - squeeze * .13;
    u.model.scale.y *= 1 + squeeze * .1;
    u.maskL.position.x = u.rest.maskL.position.x + squeeze * .055;
    u.maskR.position.x = u.rest.maskR.position.x - squeeze * .055;
  } else {
    u.maskL.position.x = u.rest.maskL.position.x; u.maskR.position.x = u.rest.maskR.position.x;
  }

  if (action.boopPulse > 0) {
    const pulse = Math.sin(action.boopPulse * Math.PI);
    const headRest = u.rest.head.scale;
    u.head.scale.set(headRest.x * (1 + pulse * .08), headRest.y * (1 - pulse * .045), headRest.z * (1 + pulse * .035));
    u.maskL.position.x = u.rest.maskL.position.x + pulse * .05;
    u.maskR.position.x = u.rest.maskR.position.x - pulse * .05;
    u.cheekL.scale.x *= 1 + pulse * .38; u.cheekR.scale.x *= 1 + pulse * .38;
  } else u.head.scale.copy(u.rest.head.scale);

  const obstacle = action.obstacle;
  const pulse = Math.sin(Math.min(1, action.time * 3.2) * Math.PI);
  if (action.type === 'cone') {
    obstacle.rotation.z = cameraSide * Math.min(.95, action.time * 2.3);
  } else if (action.type === 'box') {
    obstacle.position.y = obstacle.userData.baseY + Math.abs(Math.sin(action.time * 7)) * .16 * (1 - progress);
    obstacle.rotation.y = (obstacle.userData.pathYaw ?? Math.PI) + action.time * 1.8 * (1 - progress);
    obstacle.rotation.z = Math.sin(action.time * 8) * .11 * (1 - progress);
  } else if (action.type === 'cow') {
    const cowBodyRest = obstacle.userData.rest.body.scale;
    obstacle.userData.body.scale.set(cowBodyRest.x + pulse * .16, cowBodyRest.y - pulse * .11, cowBodyRest.z + pulse * .08);
    obstacle.userData.head.rotation.z = Math.sin(action.time * 7) * .065 * (1 - progress);
    const sidestep = THREE.MathUtils.smoothstep(progress, .15, .52);
    obstacle.userData.model.position.x = -cameraSide * sidestep * 1.12;
  } else if (action.type === 'goat') {
    obstacle.userData.head.rotation.z = Math.sin(action.time * 5) * .045;
    if (obstacle.userData.cane) obstacle.userData.cane.rotation.z = Math.sin(action.time * 10) * .09;
  }

  if (progress >= 1) {
    if (action.type === 'cow') {
      action.obstacle.userData.body.scale.copy(action.obstacle.userData.rest.body.scale);
      action.obstacle.userData.model.position.x = 0;
    }
    if (action.obstacle.userData.head) action.obstacle.userData.head.rotation.z = 0;
    if (action.obstacle.userData.cane) action.obstacle.userData.cane.rotation.z = 0;
    action.obstacle.rotation.y = action.obstacle.userData.pathYaw ?? action.obstacle.rotation.y;
    action.obstacle.position.y = action.obstacle.userData.baseY;
    cat.position.copy(action.basePosition).addScaledVector(action.tangent, -.18); cat.position.y = 0;
    cat.rotation.y = action.baseYaw;
    cat.scale.setScalar(baseScale);
    u.model.scale.set(1, 1, 1); u.model.position.set(0, 0, 0); u.model.rotation.set(0, 0, 0);
    restorePart(u, 'head'); restorePart(u, 'maskL'); restorePart(u, 'maskR'); restorePart(u, 'armL'); restorePart(u, 'armR');
    catAction = null; catStopTimer = 0; cameraCutPending = true; reactionPanel.hidden = true;
    app.classList.remove('is-reaction', 'is-impact');
    calmCat();
  }
  return true;
}

function updateCat(dt) {
  elapsed += dt;
  pokeLockout = Math.max(0, pokeLockout - dt);
  if (pokeCharges < 3) {
    pokeRecharge += dt;
    if (pokeRecharge >= 2.2) {
      pokeRecharge -= 2.2; pokeCharges++; updatePokeEnergyUI();
    }
  }
  if (elapsed - lastPokeAt > 1.4) pokeChain = 0;
  if (updateCatAction(dt)) return;
  if (updateDirectPokeAction(dt)) return;
  cat.rotation.z *= .8;
  const ahead = obstacles
    .map(obstacle => ({ obstacle, delta: (obstacle.userData.pathDistance ?? Infinity) - routeState.distance }))
    .filter(item => item.delta > -.25 && item.delta < 6.25)
    .sort((a, b) => a.delta - b.delta)[0];
  let targetLateral = 0;
  let anticipation = 0;
  if (ahead) {
    const obstacle = ahead.obstacle;
    const required = cat.userData.radius + obstacle.userData.radius;
    const lateralDifference = routeState.lateral - (obstacle.userData.pathLateral ?? 0);
    if (!obstacle.userData.hit && ahead.delta < 1.72 && Math.abs(lateralDifference) < required + .65) {
      registerHit(obstacle);
      return;
    } else if (obstacle.userData.hit && ahead.delta < 2.65 && Math.abs(lateralDifference) < required + .28) {
      anticipation = THREE.MathUtils.clamp(1 - (ahead.delta - .65) / 2, 0, 1);
      const obstacleLateral = obstacle.userData.pathLateral ?? 0;
      const rightOption = obstacleLateral + required + .38;
      const leftOption = obstacleLateral - required - .38;
      targetLateral = Math.abs(rightOption) < Math.abs(leftOption) ? rightOption : leftOption;
      const lateralLimit = activeRoute.streetWidth * .5 - cat.userData.radius - .16;
      targetLateral = THREE.MathUtils.clamp(targetLateral, -lateralLimit, lateralLimit);
    } else if (!obstacle.userData.hit && ahead.delta < 5.8 && Math.abs(lateralDifference) < required + .72) {
      anticipation = THREE.MathUtils.clamp(1 - (ahead.delta - 1.72) / 4.08, 0, 1);
    }
  }
  catAnticipation = THREE.MathUtils.lerp(catAnticipation, anticipation, Math.min(1, dt * 5));
  const currentRouteSegment = activeRoute.segments[routeState.segmentIndex] || activeRoute.segments[0];
  const distanceToTurn = currentRouteSegment.endDistance - routeState.distance;
  if (currentRouteSegment.index < activeRoute.segments.length - 1 && distanceToTurn < 1.35) {
    targetLateral *= THREE.MathUtils.smoothstep(distanceToTurn, .12, 1.35);
  }
  routeState.lateral = THREE.MathUtils.lerp(routeState.lateral, targetLateral, 1 - Math.exp(-dt * 2.8));
  const walkSpeed = (.86 + Math.sin(elapsed * .72) * .07) * (1 - anticipation * .28);
  const previousSegmentIndex = routeState.segmentIndex;
  routeState.distance = Math.min(activeRoute.totalLength, routeState.distance + dt * walkSpeed);
  const routeFrame = sampleRouteAtDistance(activeRoute, routeState.distance);
  const lookAheadFrame = sampleRouteAtDistance(activeRoute, Math.min(activeRoute.totalLength, routeState.distance + .72));
  routeState.segmentIndex = routeFrame.segmentIndex;
  if (routeState.segmentIndex !== previousSegmentIndex) routeState.lateral = 0;
  catRouteDirection.copy(routeFrame.tangent); catRouteNormal.copy(routeFrame.normal);
  cat.position.copy(routeFrame.position).addScaledVector(routeFrame.normal, routeState.lateral);
  const cadence = 9.2 + walkSpeed * 1.8;
  const step = Math.sin(elapsed * cadence);
  const moodStep = catMood > 55 ? .018 : 0;
  const tinySkip = Math.pow(Math.max(0, Math.sin(elapsed * 1.18)), 12) * (catMood < 35 ? .07 : 0);
  cat.position.y = Math.abs(step) * (.052 + moodStep) + tinySkip;
  const desiredYaw = lookAheadFrame.yaw;
  const yawDelta = Math.atan2(Math.sin(desiredYaw - cat.rotation.y), Math.cos(desiredYaw - cat.rotation.y));
  cat.rotation.y += yawDelta * (1 - Math.exp(-dt * 5.5));
  cat.userData.footL.position.y = cat.userData.rest.footL.position.y + Math.max(0, step) * .06;
  cat.userData.footR.position.y = cat.userData.rest.footR.position.y + Math.max(0, -step) * .06;
  cat.userData.armL.rotation.x = step * .3;
  cat.userData.armR.rotation.x = -step * .3;
  const glancePhase = (elapsed + hits * 1.7) % 7.2;
  const glanceBack = catMood > 20 && glancePhase > 5.65 ? Math.sin(((glancePhase - 5.65) / 1.55) * Math.PI) * (hits % 2 ? -.52 : .52) : 0;
  const headTarget = ahead && anticipation > 0 ? ((ahead.obstacle.userData.pathLateral ?? 0) - routeState.lateral) * -.14 : glanceBack;
  cat.userData.head.rotation.y = THREE.MathUtils.lerp(cat.userData.head.rotation.y, headTarget, dt * 4);
  if (ahead && anticipation > .38 && !ahead.obstacle.userData.hit) setCatExpression('surprised'); else calmCat();
  const stepSign = step > 0 ? 1 : -1;
  if (stepSign !== lastStepSign && Math.abs(step) < .25) { sound.sfx('step'); lastStepSign = stepSign; }
  const remaining = Math.max(0, activeRoute.totalLength - routeState.distance);
  destinationDistance.textContent = `${Math.ceil(remaining)}m`;
  if (remaining <= .04) finishGame();
  if (elapsed - lastHitAt > 5.2 && combo > 1) { combo = 1; comboLabel.classList.remove('is-visible'); }
}

function updateObstacles(dt, t) {
  obstacles.forEach((o, index) => {
    if (o.userData.spawn < 1) {
      o.userData.spawn = Math.min(1, o.userData.spawn + dt * 6.5);
      const eased = 1 - Math.pow(1 - o.userData.spawn, 3);
      const overshoot = 1 + Math.sin(o.userData.spawn * Math.PI) * .15;
      const base = o.userData.baseScale;
      o.scale.setScalar(base * eased * overshoot);
    }
    if (o.userData.bump > 0) {
      o.userData.bump = Math.max(0, o.userData.bump - dt * 2.6);
      o.rotation.z = Math.sin((1 - o.userData.bump) * 14) * o.userData.bump * .22;
    } else o.rotation.z *= .86;
    if (o.userData.type === 'cow' || o.userData.type === 'goat') animateCharacter(o, t + index * .4);
  });
}

function updateIntro(t) {
  animateCharacter(cat, t); animateCharacter(introCow, t + .7); animateCharacter(introGoat, t + 1.4);
  cat.position.y = Math.sin(t * 2.4) * .025;
  introCow.position.y = Math.sin(t * 2 + .8) * .025;
  introGoat.position.y = Math.sin(t * 1.7 + 1.5) * .02;
}

function updateCamera(dt) {
  const desired = new THREE.Vector3();
  const look = new THREE.Vector3();
  let followSpeed = 2.4;
  let desiredFov = 34;
  const mobile = compactViewport;

  if (phase === 'intro') {
    desired.set(mobile ? 4.8 : 5.7, mobile ? 10.4 : 9.6, mobile ? 16.2 : 14.9);
    look.set(0, mobile ? 1.1 : 1.2, mobile ? 1.25 : 1.6);
  } else if (phase === 'result' && goalOrbit > 0) {
    goalOrbit += dt * .55;
    desired.set(cat.position.x + Math.sin(goalOrbit) * 6.8, 4.8, cat.position.z + Math.cos(goalOrbit) * 6.8);
    look.set(cat.position.x, 1.35, cat.position.z);
    followSpeed = 2.2; desiredFov = 31;
  } else if (cameraReaction > 0 && catAction) {
    cameraReaction = Math.max(0, cameraReaction - dt);
    const reveal = 1 - cameraReaction / Math.max(.01, cameraReactionLength);
    desired.copy(cat.position)
      .addScaledVector(catAction.normal, cameraSide * (mobile ? 3.65 : 4.25))
      .addScaledVector(catAction.tangent, -(mobile ? 5 : 5.6));
    desired.y = mobile ? 3.55 : 3.85;
    desired.addScaledVector(catAction.normal, Math.sin(reveal * Math.PI * 1.5) * cameraSide * .55);
    desired.y += Math.sin(reveal * Math.PI) * .3;
    look.copy(cat.position).addScaledVector(catAction.normal, -cameraSide * .08); look.y = 1.82;
    followSpeed = reveal < .16 ? 8.5 : 4.2;
    desiredFov = mobile ? 31 : 29;
  } else if (directPokeAction) {
    desired.copy(directPokeAction.basePosition)
      .addScaledVector(directPokeAction.tangent, mobile ? 4.3 : 4.8)
      .addScaledVector(directPokeAction.normal, directPokeAction.side ? directPokeAction.side * (mobile ? 1.9 : 2.35) : (mobile ? 1.65 : 2.1));
    desired.y = mobile ? 3.2 : 3.65;
    look.copy(cat.position); look.y = directPokeAction.belly ? 1.12 : 1.72;
    desiredFov = mobile ? 32 : 29; followSpeed = 8.2;
  } else {
    if (phase === 'playing') {
      cameraModeTimer += dt;
      if (cameraModeTimer > cameraModeDuration) {
        cameraModeTimer = 0;
        cameraMode = (cameraMode + 1) % 5;
        cameraModeDuration = 3.25 + ((cameraMode + stageIndex) % 3) * .72;
        cameraCutPending = true;
      }
    }
    const frame = sampleRouteAtDistance(activeRoute, routeState.distance) || { tangent: catRouteDirection, normal: catRouteNormal, position: cat.position };
    const remaining = activeRoute ? activeRoute.totalLength - routeState.distance : 99;
    const crowded = Math.min(1, obstacles.filter(o => !o.userData.hit && (o.userData.pathDistance ?? -99) > routeState.distance).length / 5);
    const setRouteCamera = (sideOffset, height, backOffset, lookAhead = 1.5) => {
      desired.copy(cat.position).addScaledVector(frame.normal, sideOffset).addScaledVector(frame.tangent, -backOffset);
      desired.y = height;
      look.copy(cat.position).addScaledVector(frame.tangent, lookAhead); look.y = 1.05;
    };
    if (remaining < 6.2) {
      // A low final approach makes the destination feel different from the route.
      setRouteCamera(-(mobile ? 3.7 : 5.1), mobile ? 5.9 : 6.8, mobile ? 8.6 : 10.2, 3.3);
      desiredFov = 30; followSpeed = 2.8;
    } else if (cameraMode === 1) {
      // Front three-quarter makes the cheeks and belly directly touchable.
      desired.copy(cat.position).addScaledVector(frame.tangent, mobile ? 4.6 : 5.2).addScaledVector(frame.normal, mobile ? 2.2 : 2.8);
      desired.y = mobile ? 3.7 : 4.25; look.copy(cat.position); look.y = 1.42;
      desiredFov = mobile ? 33 : 30; followSpeed = 4.1;
    } else if (cameraMode === 2) {
      // Side tracking reveals the town profile and makes the walk read spatially.
      const side = STAGE_THEMES[stageIndex].id === 'canal' ? 1 : (stageIndex + hits) % 2 ? -1 : 1;
      setRouteCamera(side * (mobile ? 5.3 : 6.2), mobile ? 8.1 : 9.2, mobile ? 4.2 : 4.8, 1.5);
      desiredFov = 31; followSpeed = 2.5;
    } else if (cameraMode === 3) {
      // Crane view is useful when the player has filled the street with obstacles.
      setRouteCamera(-(mobile ? 5.5 : 6.8), mobile ? 15.2 : 17.4, (mobile ? 13.8 : 15.8) + crowded * 2, 2.7);
      look.y = .55;
      desiredFov = 36; followSpeed = 2.1;
    } else if (cameraMode === 4) {
      // Close over-the-shoulder shows the handcrafted rear silhouette and route turns.
      setRouteCamera(-(mobile ? 4.1 : 4.8), mobile ? 8.6 : 8.1, (mobile ? 12.5 : 12.8) + crowded * 1.8, 3.2);
      desiredFov = mobile ? 38 : 35; followSpeed = 3;
    } else {
      // Wide rear three-quarter establishes each newly generated map.
      setRouteCamera((mobile ? 4.25 : 8.7) + pointer.x * .35, mobile ? 11.8 : 13.8, (mobile ? 16.2 : 19.8) + crowded * 1.5, 2.4);
      look.y = .7;
    }
  }

  if (phase === 'playing' && !catAction && !directPokeAction && catAnticipation > .08) {
    const anticipationEase = THREE.MathUtils.smoothstep(catAnticipation, .08, .92);
    desired.lerp(look, anticipationEase * .075);
    look.y += anticipationEase * .34;
    desiredFov -= anticipationEase * 2.8;
    followSpeed += anticipationEase * 1.6;
  }

  if (cameraCutPending) {
    camera.position.copy(desired);
    cameraLook.copy(look);
    camera.fov = desiredFov;
    cameraCutPending = false;
  }
  const follow = 1 - Math.exp(-dt * followSpeed);
  camera.position.lerp(desired, follow);
  cameraLook.lerp(look, 1 - Math.exp(-dt * (cameraReaction > 0 || directPokeAction ? 6.5 : 3.2)));
  camera.fov = THREE.MathUtils.lerp(camera.fov, desiredFov, 1 - Math.exp(-dt * 4));
  camera.updateProjectionMatrix();
  if (cameraShake > .001) {
    cameraShake *= Math.pow(.015, dt);
    camera.position.x += (Math.random() - .5) * cameraShake;
    camera.position.y += (Math.random() - .5) * cameraShake;
  }
  camera.lookAt(cameraLook);
}

function animate() {
  requestAnimationFrame(animate);
  const dt = Math.min(clock.getDelta(), .05);
  const t = clock.elapsedTime;
  if (worldRoot?.visible) {
    worldRoot.userData.lanterns?.forEach(lantern => {
      lantern.position.y = lantern.userData.baseY + Math.sin(t * 2 + lantern.userData.phase) * .045;
      lantern.rotation.z = Math.sin(t * 1.7 + lantern.userData.phase) * .055;
    });
    const water = worldRoot.userData.water;
    if (water) {
      if (water.userData.waterUniforms) {
        water.userData.waterUniforms.uTime.value = t;
        water.userData.waterUniforms.uSunDirection.value.copy(sunDirection);
        water.userData.waterUniforms.uSunColor.value.copy(environmentScratch.sun).multiplyScalar(Math.min(1, sun.intensity / 3));
      }
    }
    worldRoot.userData.trees?.forEach(tree => {
      tree.rotation.z = Math.sin(t * .72 + tree.userData.windPhase) * .018;
      tree.rotation.x = Math.sin(t * .53 + tree.userData.windPhase) * .008;
    });
    worldRoot.userData.plants?.forEach(stem => {
      stem.rotation.z = Math.sin(t * 1.25 + stem.userData.phase) * .065;
    });
    const destinationMarker = worldRoot.userData.destinationMarker;
    if (destinationMarker?.userData.ring) {
      destinationMarker.userData.ring.rotation.z = t * .42;
      destinationMarker.userData.ring.scale.setScalar(.94 + Math.sin(t * 2.4) * .07);
    }
    worldRoot.userData.clouds?.forEach(cloud => {
      cloud.position.x += dt * (.15 + cloud.userData.phase * .015);
      cloud.position.y += Math.sin(t * .3 + cloud.userData.phase) * dt * .018;
      if (cloud.position.x > 23) cloud.position.x = -23;
    });
  }
  if (phase === 'playing') {
    updateObstacles(dt, t);
    updateCat(dt);
    animateCharacter(cat, t, true);
  } else if (phase === 'intro') updateIntro(t);
  else if (phase === 'result') animateCharacter(cat, t);
  updateParticles(dt);
  sound.update(phase === 'playing', catMood);
  updateCamera(dt);
  updateEnvironment(dt);
  sun.castShadow = sun.intensity > .35;
  renderer.render(scene, camera);
}

canvas.addEventListener('pointermove', event => { if (phase === 'playing') updatePointer(event); });
canvas.addEventListener('pointerdown', event => {
  if (phase !== 'playing') return;
  setPointerRay(event);
  const catHit = hitTestCat();
  if (catAction) {
    if (catHit && catHit.zone !== 'belly') boopCat();
    else showToast('ほっぺを直接ぷにっとしてね');
    return;
  }
  if (directPokeAction) return;
  if (catHit) {
    if (catHit.zone) startDirectPoke(catHit.zone, event);
    else showToast('ほっぺかお腹をつんつんしてね');
    return;
  }
  if (updatePointer(event)) placeSelected();
});
canvas.addEventListener('pointerleave', () => { if (ghost) ghost.visible = false; app.classList.remove('is-cat-hover'); });
document.querySelectorAll('.item-card').forEach(el => el.addEventListener('click', () => selectItem(el.dataset.item)));
document.querySelector('#startButton').addEventListener('click', startGame);
document.querySelector('#retryButton').addEventListener('click', () => resetGame(true));
boopButton.addEventListener('click', boopCat);
document.querySelector('#pauseButton').addEventListener('click', () => togglePause());
document.querySelector('#resumeButton').addEventListener('click', () => togglePause(false));
document.querySelector('#brandButton').addEventListener('click', showIntro);
document.querySelector('#soundButton').addEventListener('click', () => {
  soundOn = !soundOn;
  sound.setEnabled(soundOn);
  document.querySelector('#soundIcon').textContent = soundOn ? '♪' : '×';
  if (soundOn) { sound.start(); playSound('select'); }
});

window.addEventListener('keydown', event => {
  if (event.code === 'Space') { event.preventDefault(); togglePause(); }
  if (event.key >= '1' && event.key <= '4') selectItem(['cone','box','cow','goat'][Number(event.key)-1]);
});
window.addEventListener('resize', () => {
  compactViewport = detectCompactViewport();
  camera.aspect = innerWidth / innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(innerWidth, innerHeight);
  renderer.setPixelRatio(Math.min(devicePixelRatio, compactViewport ? 1.4 : 2));
  renderer.shadowMap.autoUpdate = !compactViewport;
  renderer.shadowMap.needsUpdate = true;
});
document.addEventListener('visibilitychange', () => { if (document.hidden && phase === 'playing') togglePause(true); });

updateStockUI();
animate();
