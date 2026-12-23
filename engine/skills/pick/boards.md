Columns and cards | kanban, planners, calendars, anything arranged in columns or a grid
- Three narrow columns do not fit on an iPhone. The columns are sections one below the other, each with its name and a count, and all of them can be seen or reached with one short scroll. Keep cards compact: 48 px high.
- A month is a grid of seven equal columns with cells of 48 px. The chosen day shows its entries below.
- Dragging uses pointer events, because the iPhone has no mouse: a grip of 44 px on the card with touch-action: none, setPointerCapture on pointerdown, the card follows by transform on pointermove, and document.elementsFromPoint finds the section under the finger on pointerup.
- The dragged card is lifted with a larger shadow, and the section under it gets a dashed accent outline.
- Each card also has a small quiet button that moves it to the next section, for people who cannot drag.
- An empty section shows "Drop a card here" in a dashed area of 48 px.
