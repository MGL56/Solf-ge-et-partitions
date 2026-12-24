\version "2.24.0"
% Au clair de la lune, air traditionnel. Arrangement pour débuter, écrit pour l'appli.
droite = {
  c'4 c' c' d' | e'2 d' | c'4 e' d' d' | c'1 |
  c'4 c' c' d' | e'2 d' | c'4 e' d' d' | c'1 |
  d'4 d' d' d' | a2 a | d'4 c' b a | g1 |  % la main droite seule
  c'4 c' c' d' | e'2 d' | c'4 e' d' d' | c'1 |
}
gauche = {
  R1*4 |
  c1 | c2 g | c g | c1 |
  R1*4 |
  c1 | c2 g | c g | c1 |
}
\score {
  \new PianoStaff <<
    \new Staff = "droite" { \clef treble \key c \major \time 4/4 \droite \bar "|." }
    \new Staff = "gauche" { \clef bass \key c \major \time 4/4 \gauche \bar "|." }
  >>
  \layout { }
}
