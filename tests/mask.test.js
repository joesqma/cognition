const test = require("node:test");
const assert = require("node:assert");
const { maskText } = require("../public/mask.js");

const hide = ["amy.lee@example.com", "j_smith+math@school.k12.ca.us", "bob@mail.co.uk", "x99@qq.com", "a-b@c-d.org",
  "555-123-4567", "(555) 123-4567", "555.123.4567", "+1 555 123 4567", "+86 138 1234 5678", "13812345678", "1-800-555-0199",
  "https://example.com/u/amy?id=3", "www.myschool.edu/amy", "http://t.co/abc", "discord.gg/abc123", "instagram.com/amy.l",
  "@amy_lee", "@mathkid2009", "@j.smith"];
for (const item of hide) {
  test(`hides ${item}`, () => {
    const out = maskText(`Me: ask me at ${item} ok? 3x + 7 = 31`);
    assert.match(out, /^Me: ask me at \[(email|phone|link|handle) hidden\] ok\? 3x \+ 7 = 31$/);
  });
}

const keep = ["3x + 7 = 31", "$1,500 at 4% for 3 years", "36 + 64 = 100, then 100 / 2 = 50", "555 - 123 = 432",
  "x² − 7x + 10 = 0", "0.5**3 = 0.125", "120 mi in 2 h, then 90 mi in 3 h", "1000000000 * 3", "3.14159265358",
  "(200) 150 + 3000", "f(x) = 2x@x=3", "etc. so the sum is 5.It works", "$13812345678"];
for (const item of keep) test(`keeps ${item}`, () => assert.equal(maskText(item), item));
