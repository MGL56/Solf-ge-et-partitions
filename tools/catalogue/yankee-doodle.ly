\version "2.24.0"
% Yankee Doodle. Arrangement pour débuter, écrit pour l'appli.
droite = \transpose c c' {
  g4 g a b | g b a2 | g4 g a b | g2 fis | g4 g a b | c' b a g | fis d e fis | g2 g |
  e4. fis8 e4 d | e fis g2 | d4. e8 d4 c | b,2 d | e4. fis8 e4 d | e fis g e | d g fis a |
  g2 g |
}
gauche = {
  g1 | g2 d | g1 | g2 d | g1 | c | d | g | c | c2 g | g1 | g | c | c | d | g |
}
\score {
  \new PianoStaff <<
    \new Staff = "droite" { \clef treble \key g \major \time 4/4 \droite \bar "|." }
    \new Staff = "gauche" { \clef bass \key g \major \time 4/4 \gauche \bar "|." }
  >>
  \layout { }
}
