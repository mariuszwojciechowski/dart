(function (root) {
  "use strict";

  // Geometria tarczy — ta sama co app/games/board.py (sprawdzana tymi samymi przypadkami).
  // Układ: x w prawo, y w górę (mm od środka), pole 20 na górze, numeracja zgodnie z ruchem wskazówek.
  const ORDER = [20, 1, 18, 4, 13, 6, 10, 15, 2, 17, 3, 19, 7, 16, 8, 11, 14, 9, 12, 5];
  const BULL_R = 6.35;
  const OUTER_BULL_R = 15.9;
  const TRIPLE = [99, 107];
  const DOUBLE = [162, 170];

  function fieldAt(xMm, yMm) {
    const r = Math.hypot(xMm, yMm);
    if (r <= BULL_R) return { seg: 25, ring: "D" };
    if (r <= OUTER_BULL_R) return { seg: 25, ring: "S" };
    if (r > DOUBLE[1]) return { seg: 0, ring: "MISS" };
    const angle = (((Math.atan2(xMm, yMm) * 180) / Math.PI) % 360 + 360) % 360;
    const seg = ORDER[Math.floor((angle + 9) / 18) % 20];
    if (r >= TRIPLE[0] && r <= TRIPLE[1]) return { seg, ring: "T" };
    if (r >= DOUBLE[0] && r <= DOUBLE[1]) return { seg, ring: "D" };
    return { seg, ring: "S" };
  }

  root.DartBoard = { fieldAt };
})(globalThis);
