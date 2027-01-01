import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const root = resolve(fileURLToPath(new URL("../..", import.meta.url)));
await import(pathToFileURL(resolve(root, "app/static/x01-offline.js")).href);
await import(pathToFileURL(resolve(root, "app/static/board.js")).href);
const { X01Offline, DartBoard } = globalThis;
const cases = JSON.parse(await readFile(resolve(root, "tests/x01_cases.json"), "utf8"));
let passed = 0;
let failed = 0;

function check(name, run) {
  try {
    run();
    passed += 1;
  } catch (error) {
    failed += 1;
    process.stderr.write(`FAIL ${name}: ${error.message}\n`);
  }
}

for (const testCase of cases) {
  check(testCase.name, () => {
    const state = X01Offline.replay(
      testCase.rules,
      testCase.players,
      testCase.darts,
      testCase.start_order,
    );
    const actual = X01Offline.snapshot(state);
    for (const [key, expected] of Object.entries(testCase.expected)) {
      assert.deepEqual(actual[key], expected, key);
    }
  });
}

check("snapshot ma dokładnie 16 kluczy", () => {
  const keys = Object.keys(X01Offline.snapshot(X01Offline.initialState({}, 2))).sort();
  assert.deepEqual(keys, [
    "active_seat", "darts_thrown", "finished", "last_bust", "last_checkout",
    "last_leg_winner", "last_placements", "leg_no", "legs_won", "opened",
    "scores", "set_no", "sets_won", "starter_seat", "visit_darts", "winner_seat",
  ].sort());
});

check("throwDart nie zmienia stanu wejściowego", () => {
  const state = X01Offline.initialState({}, 2);
  const before = X01Offline.snapshot(state);
  X01Offline.throwDart(state, { seg: 20, ring: "T" });
  assert.deepEqual(X01Offline.snapshot(state), before);
});

check("niepoprawna lotka rzuca błąd", () => {
  assert.throws(() => X01Offline.throwDart(
    X01Offline.initialState({}, 2), { seg: 25, ring: "T" },
  ));
});

check("lotka po końcu meczu rzuca błąd", () => {
  const state = X01Offline.replay(
    { start_score: 2, out_mode: "double" }, 1,
    [{ seg: 1, ring: "D" }],
  );
  assert.equal(X01Offline.snapshot(state).finished, true);
  assert.throws(() => X01Offline.throwDart(state, { seg: 1, ring: "D" }));
});

const boardCases = JSON.parse(await readFile(resolve(root, "tests/board_cases.json"), "utf8"));
boardCases.forEach((boardCase, index) => {
  check(`tarcza B${index + 1}`, () => {
    assert.deepEqual(
      DartBoard.fieldAt(boardCase.x, boardCase.y),
      { seg: boardCase.seg, ring: boardCase.ring },
    );
  });
});

process.stdout.write(`${passed} passed\n`);
if (failed) process.exitCode = 1;
