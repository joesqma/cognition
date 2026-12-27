"use strict";
/* Hides contact details before a chat leaves the page. */
const MASKS = [
  ["email", /[\w.+-]+@[\w-]+(?:\.[\w-]+)+/g],
  ["link", /\b(?:https?:\/\/|www\.)[^\s<>"')]+|\b[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:com|org|net|edu|gov|io|co|app|me|gg|cn|uk)\b(?:\/[^\s<>"')]*)?/gi],
  ["phone", /\+\d{1,3}[\s.-]?\(?\d{1,4}\)?(?:[\s.-]?\d{2,4}){2,4}(?!\d)|\(\d{3}\)\s?\d{3}[\s.-]?\d{4}(?!\d)|(?<![\d.$-])(?:1[-.\s])?\d{3}([-.\s])\d{3}\1\d{4}(?![\d.])|(?<![\d.$,])1[3-9]\d{9}(?![\d.])/g],
  ["handle", /(?<![\w@.])@[a-z_][\w.]*\w/gi],
];

function maskText(text) {
  return MASKS.reduce((t, [name, pattern]) => t.replace(pattern, `[${name} hidden]`), text);
}

if (typeof module !== "undefined") module.exports = { maskText };
