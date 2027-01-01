\version "2.24.0"
% God Save the King. Arrangement pour débuter, écrit pour l'appli.
droite = \transpose c c' {
  g4 g a | fis4. g8 a4 | b b c' | b4. a8 g4 | a g fis | g2. | d'4 d' d' | d'4. c'8 b4 |
  c' c' c' | c'4. b8 a4 | b c'8 b a g | b4. c'8 d'4 | e'8 c' b4 a | g2. |
}
gauche = {
  g2 e4 | d2. | g | g2 e4 | c d d | g2. | g | g | d | d | g | g | c4 d d | g2. |
}
\score {
  \new PianoStaff <<
    \new Staff = "droite" { \clef treble \key g \major \time 3/4 \droite \bar "|." }
    \new Staff = "gauche" { \clef bass \key g \major \time 3/4 \gauche \bar "|." }
  >>
  \layout { }
}
