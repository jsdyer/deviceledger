import test from "node:test";
import assert from "node:assert/strict";
import { match, normalize } from "../web/model.mjs";
test("exact identifiers preserve punctuation, repeated matches and status", () => {
  const rows = [
      ["1", "active", "Café", "A"],
      ["12", "archived", "B", "X"],
    ],
    ids = [
      ["A-1", "1", "archived"],
      ["A-1", "12", "archived"],
    ];
  assert.equal(match(rows, "a-1", "", ids).length, 2);
  assert.equal(match(rows, "a1", "", ids).length, 0);
  assert.equal(match(rows, "a-1", "archived", ids)[0][0], "12");
  assert.equal(match(rows, "1", "").length, 1);
  assert.equal(match(rows, "cafe", "").length, 1);
  assert.equal(normalize(" a b "), "A B");
});
