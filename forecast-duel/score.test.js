"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const {dailyDeck, brier, score, deckKey, restoreDaily} = require("./web/score.js");
const {cards} = require("./data/round.json");
const close = (actual, expected) => assert.ok(Math.abs(actual - expected) < 1e-12);

test("five consecutive UTC days cover all items exactly once", () => {
  const decks = Array.from({length:5}, (_,i) => dailyDeck(cards, 19042+i));
  assert.equal(new Set(decks.flat().map(c => c.id)).size, 25);
  for(const deck of decks) assert.equal(new Set(deck.map(c => c.topic)).size, 5);
  assert.deepEqual(dailyDeck(cards,19047), decks[0]);
});

test("Brier scoring and sign of calibration gap", () => {
  close(brier(.7,1), .09);
  close(brier(.7,0), .49);
  const [me] = score(cards.slice(0,2), [.4,.2]);
  close(me.rate,0);
  close(me.gap,.3);
  close(me.mean,.1);
});

test("only revealed pairs affect the score", () => {
  const results = score(cards, [.6]);
  assert.deepEqual(results, score(cards.slice(0,1), [.6]));
  close(results[1].mean, cards[0].forecasts[0]**2);
  close(results[2].mean, cards[0].forecasts[1]**2);
});

test("reference values for the whole curated snapshot", () => {
  const [me,gpt,claude] = score(cards,cards.map(c => c.result));
  close(me.mean,0);
  close(me.rate,7/25);
  close(gpt.mean,.211263);
  close(claude.mean,.21257428);
});

test("empty, out-of-range and mismatched samples are rejected", () => {
  for (const p of [-1, 1.1, NaN, null]) assert.throws(() => brier(p,1),RangeError);
  assert.throws(() => brier(1, .5), RangeError);
  assert.throws(() => score(cards, []), RangeError);
  assert.throws(() => score([], [.5]), RangeError);
});

test("daily guesses restore for the matching deck and day only", () => {
  const deck = dailyDeck(cards, 1);
  const saved = {day:1, key:deckKey(deck), guesses:[.29,.7], revealed:true};
  const fresh = () => ({deck, day:1, guesses:[], revealed:false});
  const current = fresh();
  restoreDaily(current, saved);
  assert.deepEqual(current.guesses, saved.guesses);
  assert.equal(current.revealed, true);
  for (const change of [{day:2}, {key:deckKey(deck.slice().reverse())}, {revealed:"yes"},
                        {guesses:[]}, {guesses:[.555]}, {guesses:[1.1]}, {guesses:Array(6).fill(.5)}]) {
    const blank = fresh();
    restoreDaily(blank, {...saved, ...change});
    assert.deepEqual(blank, fresh());
  }
});
