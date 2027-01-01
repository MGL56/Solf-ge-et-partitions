\version "2.24.0"
% Old MacDonald Had a Farm. Arrangement pour débuter, écrit pour l'appli.
droite = \transpose c c' {
  g4 g g d | e e d2 | b4 b a a | g2. d4 | g g g d | e e d2 | b4 b a a | g2. d8 d |
  g4 g g d8 d | g4 g g2 | g8 g g4 g8 g g4 | g8 g g g g4 g | g g g d | e e d2 | b4 b a a |
  g1 |
}
gauche = {
  g1 | c2 g | g d | g1 | g | c2 g | g d | g1 | g | g | g | g | g | c2 g | g d | g1 |
}
\score {
  \new PianoStaff <<
    \new Staff = "droite" { \clef treble \key g \major \time 4/4 \droite \bar "|." }
    \new Staff = "gauche" { \clef bass \key g \major \time 4/4 \gauche \bar "|." }
  >>
  \layout { }
}
