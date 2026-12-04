const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { resolve } = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

function setup() {
  const elements = new Map();
  const week = { innerHTML: "", classList: { add() {}, remove() {} }, querySelectorAll: () => [] };
  const modalBody = { innerHTML: "", querySelector: () => null };
  const modal = { hidden: true };
  class Element {
    attachShadow() {
      return { querySelector: () => ({ hidden: false }) };
    }
  }
  const context = {
    HTMLElement: Element,
    document: {
      createElement() {
        return {
          set textContent(value) {
            this.innerHTML = String(value).replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;");
          },
        };
      },
    },
    CSS: { supports: (_property, value) => ["#123456", "#4caf50"].includes(value) },
    window: {},
    localStorage: { getItem: () => null },
    customElements: {
      get: (name) => elements.get(name),
      define: (name, value) => elements.set(name, value),
    },
    console: { info() {}, error() {} },
    setTimeout,
    clearTimeout,
  };
  vm.runInNewContext(
    readFileSync(resolve(__dirname, "../../custom_components/kdev_family_calendar/www/family-calendar-card.js"), "utf8"),
    context
  );
  const card = new (elements.get("family-calendar-card"))();
  card.setConfig({ instance: "events-test" });
  card._hass = { states: {} };
  card._root.querySelector = (selector) => {
    if (selector === "#fc-week") return week;
    if (selector === "#fc-modal-body") return modalBody;
    if (selector === "#fc-modal") return modal;
    return null;
  };
  card._calendarList = [
    { entity_id: "calendar.family", name: "Family", color: "#123456", text_color: "#ffffff" },
    { entity_id: "calendar.alex", name: "Alex", color: "#4caf50", text_color: "#000000" },
  ];
  card._calendarPeopleState = {
    revision: 1,
    assignments: [
      {
        calendar_entity: "calendar.family",
        event_uid: "event-1",
        people: ["calendar.family", "calendar.alex"],
      },
    ],
  };
  card._calendarPeopleCanAssign = new Set(["calendar.family"]);
  card._calendarPeopleCanSelect = new Set(["calendar.family", "calendar.alex"]);
  card._hiddenList = [];
  card._settings = {};
  card._eventStyle = "colorbar";
  card._eventStyleAttr = () => "";
  card._extractDayMarkers = (events) => ({ markers: [], remaining: events });
  card._dayMarkersHtml = () => "";
  card._layoutOverlaps = () => [];
  card._isMultiDay = () => false;
  return { card, modal, modalBody, week };
}

function event() {
  return {
    uid: "event-1",
    recurrence_id: "2025-01-01T10:00:00",
    summary: "Family appointment",
    start: "2025-01-01T10:00:00",
    end: "2025-01-01T11:00:00",
    all_day: false,
  };
}

test("event assignments show colored, accessible participants in calendar layouts", () => {
  const { card, week } = setup();
  const normalized = card._normalizeEvent(card._calendarList[0], event());
  assert.deepEqual(Array.from(normalized.affected_people, (person) => person.name), ["Family", "Alex"]);

  card._days = [{ date: "2025-01-01", events: [normalized], in_month: true }];
  card._renderCondensed();
  assert.match(week.innerHTML, /aria-label="Affected people: Family, Alex"/);
  assert.equal((week.innerHTML.match(/fc-event-person-dot/g) || []).length, 2);

  card._renderMonth();
  assert.match(week.innerHTML, /fc-event-people/);

  const allDay = card._normalizeEvent(card._calendarList[0], {
    ...event(),
    all_day: true,
    start: "2025-01-01",
    end: "2025-01-02",
  });
  card._days = [{ date: "2025-01-01", events: [allDay], in_month: true }];
  card._renderSpaced();
  assert.match(week.innerHTML, /fc-allday-chip[\s\S]*fc-event-people/);
});

test("event details list people and assignment controls respect permissions", () => {
  const { card, modal, modalBody } = setup();
  const normalized = card._normalizeEvent(card._calendarList[0], event());
  card._openModal(normalized);
  assert.match(modalBody.innerHTML, /Family/);
  assert.match(modalBody.innerHTML, /Alex/);
  assert.match(modalBody.innerHTML, /id="fc-modal-people"/);
  assert.equal(modal.hidden, false);

  card._calendarPeopleCanAssign = new Set();
  card._openModal(normalized);
  assert.doesNotMatch(modalBody.innerHTML, /id="fc-modal-people"/);

  card._calendarPeopleCanSelect = new Set(["calendar.family"]);
  card._showEventPeopleForm(normalized);
  assert.match(modalBody.innerHTML, /value="calendar\.family"/);
  assert.doesNotMatch(modalBody.innerHTML, /value="calendar\.alex"/);

  const unassigned = card._normalizeEvent(card._calendarList[0], { ...event(), uid: null });
  assert.deepEqual(Array.from(unassigned.affected_people, (person) => person.name), ["Family"]);
});

test("event visibility follows assigned people and source calendar for unassigned events", () => {
  const { card } = setup();
  card._calendarPeopleState.assignments[0].people = ["calendar.alex"];
  const assigned = card._normalizeEvent(card._calendarList[0], event());
  assert.equal(assigned.affected_people_assigned, true);

  card._hiddenList = ["calendar.family"];
  assert.equal(card._visibleEvents([assigned])[0], assigned);
  card._hiddenList = ["calendar.alex"];
  assert.equal(card._visibleEvents([assigned]).length, 0);

  card._calendarPeopleState.assignments[0].people = ["calendar.missing"];
  const unavailableParticipant = card._normalizeEvent(card._calendarList[0], event());
  card._hiddenList = [];
  assert.equal(card._visibleEvents([unavailableParticipant]).length, 0);

  const unassigned = card._normalizeEvent(card._calendarList[0], { ...event(), uid: "unassigned" });
  assert.equal(unassigned.affected_people_assigned, false);
  card._hiddenList = ["calendar.family"];
  assert.equal(card._visibleEvents([unassigned]).length, 0);
  card._hiddenList = ["calendar.alex"];
  assert.equal(card._visibleEvents([unassigned])[0], unassigned);
});

test("saving people uses the event series UID and current revision", async () => {
  const { card } = setup();
  const normalized = card._normalizeEvent(card._calendarList[0], event());
  card._calendarPeopleEntry = "entry-1";
  card._refreshCalendarPeopleEvents = () => {};
  let request;
  card._hass = {
    callWS: async (message) => {
      request = message;
      return {
        data: {
          revision: 2,
          assignments: [
            {
              calendar_entity: "calendar.family",
              event_uid: "event-1",
              people: ["calendar.alex"],
            },
          ],
        },
        can_assign: ["calendar.family"],
        selectable_people: ["calendar.family", "calendar.alex"],
      };
    },
  };
  let opened;
  card._openModal = (value) => { opened = value; };

  await card._saveEventPeople(normalized, ["calendar.alex"]);

  assert.equal(request.event_uid, "event-1");
  assert.equal(request.revision, 1);
  assert.equal(Object.hasOwn(request, "recurrence_id"), false);
  assert.deepEqual(Array.from(opened.affected_people, (person) => person.name), ["Alex"]);
});
