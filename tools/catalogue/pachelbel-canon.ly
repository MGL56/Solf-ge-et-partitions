\version "2.24.0"
% Canon en ré majeur : thème. Arrangement pour débuter, écrit pour l'appli.
droite = \transpose c c' {
  fis'2 e' | d' cis' | b a | b cis' | fis'4 d' e' cis' | d' b cis' a | b g a fis |
  b g cis' a | fis'2 e' | d' cis' | b a | b cis' | d'1 |
}
gauche = {
  d2 a, | b, fis, | g, d | g, a, | d a, | b, fis, | g, d | g, a, | d a, | b, fis, | g, d |
  g, a, | d1 |
}
\score {
  \new PianoStaff <<
    \new Staff = "droite" { \clef treble \key d \major \time 4/4 \droite \bar "|." }
    \new Staff = "gauche" { \clef bass \key d \major \time 4/4 \gauche \bar "|." }
  >>
  \layout { }
}
