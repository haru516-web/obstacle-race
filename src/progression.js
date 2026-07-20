export const RESIDENT_CONFIG = Object.freeze({
  komugi: {
    id: 'komugi',
    name: 'こむぎ',
    type: 'cat',
    color: '#ee8d58',
    rewardAt: 58,
    favoriteTreat: 'おさかなサブレ',
    initialBond: 12,
  },
  mochiushi: {
    id: 'mochiushi',
    name: 'もちうし',
    type: 'cow',
    color: '#ef8d86',
    rewardAt: 64,
    favoriteTreat: 'みるくプリン',
    initialBond: 8,
  },
  mofujii: {
    id: 'mofujii',
    name: 'もふじい',
    type: 'goat',
    color: '#c99d72',
    rewardAt: 70,
    favoriteTreat: 'ふわふわ大福',
    initialBond: 16,
  },
});

const STORAGE_KEY = 'muu-town-bonds-v2';
const ACTION_IRRITATION = Object.freeze({ block: 18, poke: 7, flick: 24, throw: 28 });
const clamp = (value, min = 0, max = 100) => Math.min(max, Math.max(min, value));

function readSavedProgress(storage) {
  try {
    const parsed = JSON.parse(storage?.getItem(STORAGE_KEY) || '{}');
    return parsed && typeof parsed === 'object' ? parsed : {};
  } catch {
    return {};
  }
}

function saveProgress(storage, state) {
  try {
    const persistent = Object.fromEntries(Object.entries(state).map(([id, resident]) => [id, {
      bond: resident.bond,
      treatsGiven: resident.treatsGiven,
      bestMood: resident.bestMood,
    }]));
    storage?.setItem(STORAGE_KEY, JSON.stringify(persistent));
  } catch {
    // Storage can be unavailable in privacy mode. The current session still works.
  }
}

export function createResidentProgress(storage = globalThis.localStorage) {
  const saved = readSavedProgress(storage);
  const state = Object.fromEntries(Object.values(RESIDENT_CONFIG).map(config => {
    const previous = saved[config.id] || {};
    return [config.id, {
      ...config,
      mood: 0,
      bond: clamp(Number(previous.bond ?? config.initialBond)),
      treatsGiven: Math.max(0, Number(previous.treatsGiven ?? 0)),
      bestMood: clamp(Number(previous.bestMood ?? 0)),
      rewardReady: false,
      interactionCount: 0,
      lastAction: null,
    }];
  }));
  const listeners = new Set();

  const snapshot = () => Object.fromEntries(Object.entries(state).map(([id, resident]) => [id, { ...resident }]));
  const emit = (event) => {
    const current = snapshot();
    listeners.forEach(listener => listener(current, event));
    return current;
  };

  function irritate(id, action, amount = ACTION_IRRITATION[action] ?? 0) {
    const resident = state[id];
    if (!resident) return null;
    const before = resident.mood;
    resident.mood = clamp(resident.mood + Math.max(0, amount));
    resident.bestMood = Math.max(resident.bestMood, resident.mood);
    resident.interactionCount += 1;
    resident.lastAction = action;
    const becameReady = !resident.rewardReady && resident.mood >= resident.rewardAt;
    if (becameReady) resident.rewardReady = true;
    saveProgress(storage, state);
    emit({ type: 'irritate', id, action, before, after: resident.mood, becameReady });
    return { resident: { ...resident }, before, becameReady };
  }

  function giveTreat(id) {
    const resident = state[id];
    if (!resident?.rewardReady) return null;
    const overflow = Math.max(0, resident.mood - resident.rewardAt);
    const bondGain = 12 + Math.min(8, Math.floor(overflow / 5));
    resident.bond = clamp(resident.bond + bondGain);
    resident.treatsGiven += 1;
    resident.mood = clamp(resident.mood - resident.rewardAt - 12);
    resident.rewardReady = resident.mood >= resident.rewardAt;
    resident.lastAction = 'treat';
    saveProgress(storage, state);
    emit({ type: 'treat', id, bondGain, treat: resident.favoriteTreat });
    return { resident: { ...resident }, bondGain, treat: resident.favoriteTreat };
  }

  function resetSession({ keepMood = false } = {}) {
    Object.values(state).forEach(resident => {
      if (!keepMood) resident.mood = 0;
      resident.rewardReady = resident.mood >= resident.rewardAt;
      resident.interactionCount = 0;
      resident.lastAction = null;
    });
    emit({ type: 'reset' });
  }

  return {
    state,
    snapshot,
    irritate,
    giveTreat,
    resetSession,
    subscribe(listener) {
      listeners.add(listener);
      listener(snapshot(), { type: 'init' });
      return () => listeners.delete(listener);
    },
  };
}

export function bondLevel(value) {
  return Math.min(5, Math.max(1, Math.floor(clamp(value) / 20) + 1));
}
