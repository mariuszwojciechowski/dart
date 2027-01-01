(function (root) {
  "use strict";

  const DEFAULT_RULES = {
    start_score: 501,
    in_mode: "straight",
    out_mode: "double",
    legs_to_win: 1,
    sets_to_win: null,
    leg_end: "first_checkout",
  };

  function copyState(state, changes) {
    return Object.assign({}, state, changes);
  }

  function initialState(rules, players, startOrder) {
    rules = Object.assign({}, DEFAULT_RULES, rules || {});
    players = players === undefined ? 2 : players;
    if (!Number.isInteger(players) || players < 1 || players > 4) {
      throw new Error("players must be between 1 and 4");
    }
    const order = startOrder === undefined || startOrder === null
      ? Array.from({ length: players }, (_, seat) => seat)
      : Array.from(startOrder);
    if (order.length !== players || new Set(order).size !== players ||
        order.some((seat) => !Number.isInteger(seat) || seat < 0 || seat >= players)) {
      throw new Error("start_order must contain each seat exactly once");
    }
    const opened = rules.in_mode === "straight";
    return {
      rules,
      players,
      start_order: order,
      starter_index: 0,
      scores: Array(players).fill(rules.start_score),
      opened: Array(players).fill(opened),
      active_seat: order[0],
      visit_darts: 0,
      visit_start_score: rules.start_score,
      visit_start_opened: opened,
      leg_active: Array(players).fill(true),
      leg_places: [],
      legs_won: Array(players).fill(0),
      sets_won: Array(players).fill(0),
      set_no: 1,
      leg_no: 1,
      finished: false,
      winner_seat: null,
      last_bust: false,
      last_checkout: false,
      last_leg_winner: null,
      last_placements: [],
      darts_thrown: 0,
    };
  }

  function snapshot(state) {
    return {
      scores: state.scores.slice(),
      opened: state.opened.slice(),
      active_seat: state.active_seat,
      starter_seat: state.start_order[state.starter_index],
      visit_darts: state.visit_darts,
      legs_won: state.legs_won.slice(),
      sets_won: state.sets_won.slice(),
      set_no: state.set_no,
      leg_no: state.leg_no,
      finished: state.finished,
      winner_seat: state.winner_seat,
      last_bust: state.last_bust,
      last_checkout: state.last_checkout,
      last_leg_winner: state.last_leg_winner,
      last_placements: state.last_placements.map((place) => place.slice()),
      darts_thrown: state.darts_thrown,
    };
  }

  function dartPoints(dart) {
    const seg = dart && dart.seg;
    const ring = dart && dart.ring;
    if (ring === "MISS") {
      if (seg !== 0) throw new Error("MISS requires seg=0");
      return 0;
    }
    if (ring !== "S" && ring !== "D" && ring !== "T") {
      throw new Error("ring must be S, D, T or MISS");
    }
    if (ring === "T" && !(seg >= 1 && seg <= 20)) {
      throw new Error("triple must target 1..20");
    }
    if ((ring === "S" || ring === "D") &&
        !((seg >= 1 && seg <= 20) || seg === 25)) {
      throw new Error("single/double must target 1..20 or 25");
    }
    return seg * { S: 1, D: 2, T: 3 }[ring];
  }

  function isOpeningDart(dart, mode) {
    if (mode === "straight") return true;
    if (mode === "double") return dart.ring === "D";
    return dart.ring === "D" || dart.ring === "T";
  }

  function isCheckoutDart(dart, mode) {
    if (mode === "straight") return true;
    if (mode === "double") return dart.ring === "D";
    return dart.ring === "D" || dart.ring === "T";
  }

  function nextActive(state, afterSeat) {
    const index = state.start_order.indexOf(afterSeat);
    for (let offset = 1; offset <= state.players; offset += 1) {
      const seat = state.start_order[(index + offset) % state.players];
      if (state.leg_active[seat]) return seat;
    }
    return afterSeat;
  }

  function newLeg(state, legsWon, setsWon, setNo, legNo, lastWinner,
                  placements, isFinished, winner) {
    if (isFinished) {
      return copyState(state, {
        legs_won: legsWon,
        sets_won: setsWon,
        set_no: setNo,
        leg_no: legNo,
        finished: true,
        winner_seat: winner,
        last_leg_winner: lastWinner,
        last_placements: placements,
        leg_places: placements,
        visit_darts: 0,
      });
    }
    const starterIndex = (setNo - 1 + legNo - 1) % state.players;
    const opened = state.rules.in_mode === "straight";
    return copyState(state, {
      starter_index: starterIndex,
      scores: Array(state.players).fill(state.rules.start_score),
      opened: Array(state.players).fill(opened),
      active_seat: state.start_order[starterIndex],
      visit_darts: 0,
      visit_start_score: state.rules.start_score,
      visit_start_opened: opened,
      leg_active: Array(state.players).fill(true),
      leg_places: [],
      legs_won: legsWon,
      sets_won: setsWon,
      set_no: setNo,
      leg_no: legNo,
      finished: false,
      winner_seat: null,
      last_leg_winner: lastWinner,
      last_placements: placements,
    });
  }

  function finishLeg(state, winner, placements) {
    const legs = state.legs_won.slice();
    legs[winner] += 1;
    const sets = state.sets_won.slice();
    let setNo = state.set_no;
    let legNo = state.leg_no + 1;
    const setWon = legs[winner] >= state.rules.legs_to_win;
    let matchWon;
    if (setWon && state.rules.sets_to_win !== null) {
      sets[winner] += 1;
      for (let seat = 0; seat < state.players; seat += 1) legs[seat] = 0;
      matchWon = sets[winner] >= state.rules.sets_to_win;
      if (!matchWon) {
        setNo += 1;
        legNo = 1;
      }
    } else {
      matchWon = setWon;
    }
    return newLeg(state, legs, sets, setNo, legNo, winner, placements,
      matchWon, matchWon ? winner : null);
  }

  function endVisit(state, scores, opened, seat, bust) {
    const nextSeat = nextActive(state, seat);
    return copyState(state, {
      scores,
      opened,
      active_seat: nextSeat,
      visit_darts: 0,
      visit_start_score: scores[nextSeat],
      visit_start_opened: opened[nextSeat],
      last_bust: Boolean(bust),
      last_checkout: false,
    });
  }

  function throwDart(state, dart) {
    if (state.finished) throw new Error("match is finished");
    const pointsValue = dartPoints(dart);
    const seat = state.active_seat;
    const startScore = state.visit_darts === 0
      ? state.scores[seat]
      : state.visit_start_score;
    const startOpened = state.visit_darts === 0
      ? state.opened[seat]
      : state.visit_start_opened;
    const isOpened = state.opened[seat];
    const opensNow = !isOpened && isOpeningDart(dart, state.rules.in_mode);
    const points = isOpened || opensNow ? pointsValue : 0;
    const opened = state.opened.slice();
    const scores = state.scores.slice();
    if (opensNow) opened[seat] = true;
    const remaining = scores[seat] - points;
    const strictOut = state.rules.out_mode !== "straight";
    const checkout = remaining === 0 && isCheckoutDart(dart, state.rules.out_mode);
    const bust = remaining < 0 ||
      (strictOut && (isOpened || opensNow) && remaining === 1) ||
      (remaining === 0 && !checkout);
    const thrown = state.darts_thrown + 1;
    const used = state.visit_darts + 1;

    if (bust) {
      scores[seat] = startScore;
      opened[seat] = startOpened;
      const ended = endVisit(state, scores, opened, seat, true);
      return copyState(ended, { darts_thrown: thrown });
    }

    scores[seat] = remaining;
    if (checkout) {
      if (state.rules.leg_end === "placements") {
        const places = state.leg_places.map((place) => place.slice());
        places.push([seat, places.length + 1]);
        const active = state.leg_active.slice();
        active[seat] = false;
        const updated = copyState(state, {
          scores,
          opened,
          leg_active: active,
          leg_places: places,
          last_bust: false,
          last_checkout: true,
          darts_thrown: thrown,
        });
        const lastActive = active.flatMap((alive, candidate) => alive ? [candidate] : []);
        if (lastActive.length === 0) {
          return finishLeg(updated, places[0][0], places);
        }
        if (lastActive.length === 1) {
          places.push([lastActive[0], places.length + 1]);
          return finishLeg(copyState(updated, { leg_places: places }), places[0][0], places);
        }
        const nextSeat = nextActive(updated, seat);
        return copyState(updated, {
          active_seat: nextSeat,
          visit_darts: 0,
          visit_start_score: updated.scores[nextSeat],
          visit_start_opened: updated.opened[nextSeat],
        });
      }
      const winnerState = copyState(state, {
        scores,
        opened,
        last_bust: false,
        last_checkout: true,
        darts_thrown: thrown,
      });
      return finishLeg(winnerState, seat, []);
    }

    const updated = copyState(state, {
      scores,
      opened,
      visit_darts: used,
      visit_start_score: startScore,
      visit_start_opened: startOpened,
      last_bust: false,
      last_checkout: false,
      darts_thrown: thrown,
    });
    if (used === 3) return endVisit(updated, updated.scores, updated.opened, seat, false);
    return updated;
  }

  function replay(rules, players, darts, startOrder) {
    let state = initialState(rules, players, startOrder);
    for (const dart of darts || []) state = throwDart(state, dart);
    return state;
  }

  root.X01Offline = { initialState, throwDart, replay, snapshot };
})(globalThis);
