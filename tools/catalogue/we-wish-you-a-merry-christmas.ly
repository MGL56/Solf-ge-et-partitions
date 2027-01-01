\version "2.24.0"
% We Wish You a Merry Christmas. Arrangement pour débuter, écrit pour l'appli.
droite = \transpose c c' {
  d4 | g g8 a g fis | e4 e e | a a8 b a g | fis4 d d | b b8 c' b a | g4 e d8 d |
  e4 a fis | g2 d4 | g g g | fis2 fis4 | g fis e | d2 a4 | b a g | d' d d8 d | e4 a fis |
  g2 |
}
gauche = {
  r4 | g2. | c | a, | d | g | c | c2 d4 | g2. | g | d | e2 c4 | d2. | g | d | c2 d4 | g2 |
}
\score {
  \new PianoStaff <<
    \new Staff = "droite" { \clef treble \key g \major \time 3/4 \partial 4 \droite \bar "|." }
    \new Staff = "gauche" { \clef bass \key g \major \time 3/4 \partial 4 \gauche \bar "|." }
  >>
  \layout { }
}
