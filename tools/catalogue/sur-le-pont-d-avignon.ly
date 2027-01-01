\version "2.24.0"
% Sur le pont d'Avignon. Arrangement pour débuter, écrit pour l'appli.
droite = \transpose c c' {
  \repeat unfold 2 { g8 g g4 | a8 a a4 | b8 c' d' g | fis g a d | g g g4 | a8 a a4 |
  b8 c' d' g | a fis g4 | }
}
gauche = {
  R2*8 | g2 | d | g | d | g | d | g | d4 g |
}
\score {
  \new PianoStaff <<
    \new Staff = "droite" { \clef treble \key g \major \time 2/4 \droite \bar "|." }
    \new Staff = "gauche" { \clef bass \key g \major \time 2/4 \gauche \bar "|." }
  >>
  \layout { }
}
