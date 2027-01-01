\version "2.24.0"
% Amazing Grace. Arrangement pour débuter, écrit pour l'appli.
droite = \transpose c c' {
  d4 | g2 b8 g | b2 a4 | g2 e4 | d2 d4 | g2 b8 g | b2 a4 | d'2. ~ | d'2 b4 |
  d'4. b8 d' b | g2 d4 | e4. g8 g e | d2 d4 | g2 b8 g | b2 a4 | g2. ~ | g2 |
}
gauche = {
  r4 | g2. | g | c | g | g | g | d | d | g | g | c | g | g | d | g ~ | g2 |
}
\score {
  \new PianoStaff <<
    \new Staff = "droite" { \clef treble \key g \major \time 3/4 \partial 4 \droite \bar "|." }
    \new Staff = "gauche" { \clef bass \key g \major \time 3/4 \partial 4 \gauche \bar "|." }
  >>
  \layout { }
}
