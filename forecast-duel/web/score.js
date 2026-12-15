"use strict";

// Five consecutive UTC dates visit each market once. Changing order by topic
// keeps the daily set reproducible without storing or transmitting a profile.
function dailyDeck(cards, day) {
  const topics = [...new Set(cards.map(card => card.topic))];
  const rotation = ((day % 5) + 5) % 5;
  const picks = topics.map((topic, i) =>
    cards.filter(card => card.topic === topic)[(rotation + 2 * i) % 5]);
  return picks.slice(rotation).concat(picks.slice(0, rotation));
}

// Stored guesses are meaningful only for the same ordered, scored questions.
function deckKey(deck) {
  return JSON.stringify(deck.map(c => [c.source, c.id, c.rule, c.result, c.market, c.forecasts]));
}

function restoreDaily(round, saved) {
  if (saved?.day !== round.day || saved.key !== deckKey(round.deck) ||
      typeof saved.revealed !== "boolean" || !Array.isArray(saved.guesses) ||
      saved.guesses.length > round.deck.length || (saved.revealed && !saved.guesses.length) ||
      !saved.guesses.every(p => Number.isFinite(p) && p >= 0 && p <= 1 &&
          p === Math.round(p * 100) / 100)) return;
  round.guesses = saved.guesses.slice();
  round.revealed = saved.revealed;
}

function brier(p, outcome) {
  if (!(Number.isFinite(p) && p >= 0 && p <= 1 && [0, 1].includes(outcome))) {
    throw new RangeError("Expected a probability and a binary outcome");
  }
  return (p - outcome) ** 2;
}

function score(deck, guesses) {
  if (!guesses.length || guesses.length > deck.length) throw new RangeError("Invalid sample");
  return [0,1,2].map(side => {
    let total = 0, sumP = 0, countYes = 0;
    guesses.forEach((guess, i) => {
      const card = deck[i];
      const p = [guess, ...card.forecasts][side];
      total += brier(p, card.result);
      sumP += p;
      countYes += card.result;
    });
    const n = guesses.length;
    return {mean: total / n, rate: countYes / n, forecast: sumP / n, gap: (sumP - countYes) / n};
  });
}

if (typeof module !== "undefined") module.exports = {dailyDeck, brier, score, deckKey, restoreDaily};
