import { expect, it } from "vitest";
import { isHired, veteranOf } from "./veteran";

it("reads where a veteran comes from and who draws a wage", () => {
  expect(veteranOf('{"veteran":{"of":"Salt and Lanterns","of_id":3}}')).toBe("Salt and Lanterns");
  expect(veteranOf("{}")).toBe("");
  expect(veteranOf("not json")).toBe("");
  expect(isHired('{"hired":{"wage":10}}')).toBe(true);
  expect(isHired("")).toBe(false);
});
