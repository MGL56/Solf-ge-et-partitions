\version "2.24.0"
% London Bridge. Arrangement pour débuter, écrit pour l'appli.
droite = \transpose c c' {
  g4. a8 g4 f | e f g2 | d4 e f2 | e4 f g2 | g4. a8 g4 f | e f g2 | d2 g | e4 c2. |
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
