\version "2.24.0"
% Mary Had a Little Lamb. Arrangement pour débuter, écrit pour l'appli.
droite = \transpose c c' {
  e4 d c d | e e e2 | d4 d d2 | e4 g g2 | e4 d c d | e e e e | d d e d | c1 |
}
gauche = {
  c1 | c | g | c | c | c | g | c |
}
\score {
  \new PianoStaff <<
    \new Staff = "droite" { \clef treble \key c \major \time 4/4 \droite \bar "|." }
    \new Staff = "gauche" { \clef bass \key c \major \time 4/4 \gauche \bar "|." }
  >>
  \layout { }
}
