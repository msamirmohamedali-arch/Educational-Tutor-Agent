import test from "node:test";
import assert from "node:assert/strict";
import {descent,bubbleSteps,traverse} from "../src/visualAlgorithms.js";
test("lecture quadratic converges at alpha .1",()=>{
  const points=descent(.1);
  assert.equal(points[0].loss,81);
  assert.ok(Math.abs(points[1].loss-33.21)<1e-8);
  assert.ok(points.at(-1).loss<points[1].loss);
});
test("alpha .3 overshoots",()=>assert.ok(descent(.3)[1].loss>81));
test("sort and traversal",()=>{
  assert.deepEqual(bubbleSteps([9,3,7,2]).at(-1).values,[2,3,7,9]);
  assert.deepEqual(traverse("BFS").at(-1).order,["A","B","C","D","E","F"]);
  assert.equal(new Set(traverse("DFS").at(-1).order).size,6);
});
