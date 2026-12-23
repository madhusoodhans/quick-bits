Games | board games, cards, puzzles, anything with turns, levels or a score
- The whole game fits on the screen without scrolling. The board is as wide as the screen minus 32 px, with square cells from CSS grid and aspect-ratio 1, at most 480 px high, with the same small gap across and down. It is drawn from the first moment, not after a start button.
- Above it one line says whose turn it is or what to do, with the scores in one small row of their own, not beside the title. Controls such as number keys stand below the board, in reach of the thumb.
- Pieces have shape and depth: SVG or CSS shapes with a slightly darker edge, never plain letters for discs or emoji for pictures. Two players differ in shape or mark as well as colour.
- Empty cells are clearly visible against the board. A pressed cell answers at once. The last move is ringed, and the winning line is highlighted while the rest fades.
- Moves are animated: a disc drops, a card turns over (rotateY, 250 ms), a mark scales in.
- The end shows a message right by the board with one "Play again" or "Next level" button, both hidden until then. The final board stays visible.
