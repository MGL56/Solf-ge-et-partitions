\version "2.24.0"
% Row, Row, Row Your Boat. Arrangement pour débuter, écrit pour l'appli.
droite = \transpose c c' {
  \repeat unfold 2 { c4. c | c4 d8 e4. | e4 d8 e4 f8 | g2. | c'8 c' c' g g g |
  e e e c c c | g4 f8 e4 d8 | c2. | }
}
gauche = {
  R2.*8 | c2. | c | c | c | c | c | g4. g | c2. |
}
\score {
  \new PianoStaff <<
    \new Staff = "droite" { \clef treble \key c \major \time 6/8 \droite \bar "|." }
    \new Staff = "gauche" { \clef bass \key c \major \time 6/8 \gauche \bar "|." }
  >>
  \layout { }
}
