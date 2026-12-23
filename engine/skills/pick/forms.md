Forms and inputs | calculators, converters, anything where people type or choose values
- Fields are rows of one grouped card: label on the left, value right-aligned with its unit on the right, no box around the field. The whole row is the label.
- Two to five fixed choices are a segmented control or a row of equal pills with the chosen one filled (aria-pressed), not a select. All of them fit in one row (display: grid, equal columns, no tick inside), and their label stands above them, not beside.
- Whole numbers with a small range get round minus and plus buttons of 44 px around the value, which is a number input that can be typed in as well. A range with a feel to it gets a slider as wide as the card, with a 28 px knob, that shows its value.
- The unit or currency sign touches its number. The result stands above the fields when it changes while typing, so the keyboard never covers it. Use a button only when working it out is a clear moment, such as Generate.
- Start with sensible values and work out the result from them in the first render, so an answer shows at once, unless the user must supply their own. Such a start value is really in the field, not a placeholder.
