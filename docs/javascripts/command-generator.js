// Turn the static command tabs into a form that writes the command.
//
// Use cases, questions, defaults and conditions come from the JSON embedded in
// the page, generated from the official templates by
// .scripts/dev/generate_docs_widgets.py.

// ---- Rendering: same rules as generate_docs_widgets.py ----

function applies(item, values) {
  return Object.entries(item.when ?? {}).every(([name, allowed]) =>
    allowed.includes(values[name]),
  );
}

function resolveValues({ groups }, answers) {
  const fields = groups.flatMap((group) => group.fields);
  const values = {};
  for (const { name, value } of fields) {
    const answer = answers[name];
    values[name] = answer === undefined || answer === "" ? value : answer;
  }
  const resolved = { ...values };
  for (const field of fields) {
    if (!applies(field, values)) resolved[field.name] = field.default;
  }
  return resolved;
}

function quoteArgument(text, shell) {
  if (/^[A-Za-z0-9_+=:.~/-]+$/.test(text)) return text;
  const quote = shell === "powershell" ? "''" : String.raw`'\''`;
  return `'${text.replaceAll("'", () => quote)}'`;
}

function renderCommand(model, answers, shell) {
  const values = resolveValues(model, answers);
  const folder = `./${values.project_name.split("/").at(-1)}`;
  const destination = quoteArgument(values.destination || folder, shell);
  const create = `womm create ${values.template} ${destination}`;
  const parts = [values.ask ? create : `${create} --defaults`];
  for (const field of model.groups.flatMap((group) => group.fields)) {
    const value = values[field.name];
    if (field.key && value !== field.default && applies(field, values)) {
      parts.push(`--data ${quoteArgument(`${field.key}=${value}`, shell)}`);
    }
  }
  for (const name of ["setup", "pretend"]) if (values[name]) parts.push(`--${name}`);
  return `${parts.join(shell === "powershell" ? " `\n  " : " \\\n  ")}\n`;
}

function renderNotes(model, answers) {
  const values = resolveValues(model, answers);
  const isMet = (rule) => !rule || !new RegExp(rule.pattern).test(values[rule.field]);
  return model.notes
    .filter((note) => applies(note, values) && isMet(note.unless))
    .map((note) => note.text)
    .join(" ");
}

// ---- Code block ----

function codeTokenClass(token) {
  if (token.startsWith("'")) return "s1";
  if (token.startsWith("--")) return "nt";
  return token === "womm" ? "nf" : "n";
}

// Write into <code>, coloured with the Pygments classes the theme already
// styles. Tokens present before and after the change keep their element.
function writeCode(code, source) {
  const kept = Map.groupBy(code.querySelectorAll("[data-token]"), (el) => el.textContent);
  const parts = [];
  let end = 0;
  for (const { 0: token, index } of source.matchAll(/'[^']*'|--?[\w-]+|[\w@~./:+-]+/g)) {
    const gap = source.slice(end, index);
    end = index + token.length;
    const span = kept.get(token)?.shift() ?? document.createElement("span");
    span.className = codeTokenClass(token);
    span.dataset.token = "";
    span.textContent = token;
    parts.push(gap, span);
  }
  // The theme lays out the children of <code> as one grid row each.
  const block = document.createElement("span");
  block.append(...parts, source.slice(end));
  code.replaceChildren(block);
}

// Same, with the tokens gliding to their new place and the new ones fading in.
function morphCode(code, source) {
  const before = new Map();
  for (const token of code.querySelectorAll("[data-token]")) {
    before.set(token, token.getBoundingClientRect());
  }
  writeCode(code, source);
  if (!before.size || matchMedia("(prefers-reduced-motion: reduce)").matches) return;

  for (const token of code.querySelectorAll("[data-token]")) {
    const from = before.get(token);
    const to = token.getBoundingClientRect();
    const start = from
      ? { transform: `translate(${from.x - to.x}px, ${from.y - to.y}px)` }
      : { opacity: 0 };
    token.animate([start, {}], { duration: 380, easing: "cubic-bezier(.2,.8,.2,1)" });
  }
}

// ---- Form ----

function createElement(tag, properties, ...children) {
  const element = Object.assign(document.createElement(tag), properties);
  element.append(...children);
  return element;
}

function createChoices({ name, label, value, choices }) {
  const options = choices.map((choice) => {
    const text = createElement("span", {}, choice.label);
    if (choice.detail) text.append(createElement("small", {}, choice.detail));
    const radio = createElement("input", {
      type: "radio", name, value: choice.value, checked: choice.value === value,
    });
    return createElement("label", {}, radio, text);
  });
  return createElement(
    "fieldset",
    {},
    createElement("legend", {}, label),
    createElement("div", { className: "ez-choices" }, ...options),
  );
}

function createField(field) {
  if (field.choices) return createChoices(field);
  const text = createElement("span", {}, field.label);
  if (typeof field.value === "boolean") {
    const input = createElement("input", { type: "checkbox", name: field.name });
    return createElement("label", { className: "ez-switch" }, text, input);
  }
  const input = createElement("input", {
    type: "text",
    name: field.name,
    placeholder: field.hint ?? String(field.value),
    spellcheck: false,
    autocomplete: "off",
  });
  return createElement("label", { className: "ez-text" }, text, input);
}

function mountCommandGenerator(generator) {
  // document$ may emit again for a page that is already set up.
  if (generator.querySelector("form")) return;

  const model = JSON.parse(generator.querySelector("script").textContent);
  const fields = model.groups.flatMap((group) => group.fields);
  const result = generator.querySelector(".ez-generator__result");
  const command = result.querySelector("pre > code");

  const useCases = createChoices({
    name: "use-case",
    label: "Use case",
    value: model.useCases[0].id,
    choices: model.useCases.map(({ id, label, detail }) => ({ value: id, label, detail })),
  });
  useCases.className = "ez-generator__cases";
  const formats = createChoices({
    name: "format", label: "Terminal", value: "bash", choices: model.formats,
  });
  formats.className = "ez-generator__formats";

  const rows = new Map(fields.map((field) => [field, createField(field)]));
  // Same name: the browser keeps a single group open, the project first.
  const groups = model.groups.map((group, index) =>
    createElement(
      "details",
      { name: "ez-options", open: index === 0 },
      createElement("summary", {}, group.label),
      createElement(
        "div",
        { className: "ez-generator__options" },
        ...group.fields.map((field) => rows.get(field)),
      ),
    ),
  );
  const form = createElement(
    "form",
    {},
    useCases,
    createElement("div", { className: "ez-generator__groups" }, ...groups),
    formats,
  );
  const notes = createElement("p", { className: "ez-generator__notes" });
  notes.setAttribute("role", "status");
  result.append(notes);

  function update(write) {
    const answers = Object.fromEntries(
      fields.map(({ name, value }) => {
        const control = form.elements[name];
        return [name, typeof value === "boolean" ? control.checked : control.value.trim()];
      }),
    );
    const values = resolveValues(model, answers);
    for (const [field, row] of rows) row.hidden = !applies(field, values);

    write(command, renderCommand(model, answers, form.elements.format.value));
    const text = renderNotes(model, answers);
    // Announced by screen readers, so only touched when it changes.
    if (notes.textContent !== text) notes.textContent = text;
    notes.hidden = !text;
  }

  // Set the switches and choices of a use case. What the reader typed stays.
  function selectUseCase() {
    const id = form.elements["use-case"].value;
    const { values } = model.useCases.find((useCase) => useCase.id === id);
    for (const field of fields) {
      const control = form.elements[field.name];
      const value = values[field.name] ?? field.value;
      if (typeof value === "boolean") control.checked = value;
      else if (field.choices) control.value = value;
    }
  }

  form.addEventListener("input", ({ target }) => {
    if (target.name === "use-case") selectUseCase();
    update(target.type === "text" ? writeCode : morphCode);
  });
  form.addEventListener("submit", (event) => event.preventDefault());

  generator.querySelector(".ez-generator__static").hidden = true;
  generator.prepend(form);
  result.hidden = false;
  selectUseCase();
  update(writeCode);
}

document$.subscribe(() => {
  document.querySelectorAll(".ez-generator").forEach(mountCommandGenerator);
});
