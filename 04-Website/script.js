"use strict";
// Demonstration only: this script never sends or stores anything typed into the form.
document.documentElement.classList.add("js");

const menuButton = document.querySelector(".menu-button");
const menu = document.getElementById("menu");

function setMenu(open) {
  menu.classList.toggle("open", open);
  menuButton.setAttribute("aria-expanded", String(open));
}
menuButton.addEventListener("click", () => setMenu(!menu.classList.contains("open")));
menu.addEventListener("click", (event) => { if (event.target.closest("a")) setMenu(false); });
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && menu.classList.contains("open")) { setMenu(false); menuButton.focus(); }
});

const form = document.getElementById("contact-form");
const status = document.getElementById("form-status");
const fields = ["name", "email", "message"].map((id) => document.getElementById(id));
form.querySelector("fieldset").disabled = false;

function problemWith(field) {
  const value = field.value.trim();
  if (!value) return "Please fill in this field.";
  if (field.type === "email" && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value)) return "Please enter an email like you@example.com.";
  if (field.id === "message" && value.length < 10) return "Please write at least 10 characters.";
  return "";
}

function check(field) {
  const problem = problemWith(field);
  document.getElementById(field.id + "-error").textContent = problem;
  field.setAttribute("aria-invalid", String(Boolean(problem)));
  return !problem;
}

fields.forEach((field) => field.addEventListener("input", () => {
  status.textContent = "";
  if (field.getAttribute("aria-invalid") === "true") check(field);
}));

form.addEventListener("submit", (event) => {
  event.preventDefault(); // stop the browser sending the form anywhere
  const invalid = fields.filter((field) => !check(field));
  if (invalid.length) {
    status.textContent = "";
    invalid[0].focus();
    return;
  }
  form.reset();
  fields.forEach((field) => field.removeAttribute("aria-invalid"));
  status.textContent = "Demo complete: your details passed the checks. Nothing was sent or saved.";
});
