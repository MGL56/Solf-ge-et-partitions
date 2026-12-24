\version "2.24.0"
% À la claire fontaine, air traditionnel. Arrangement pour débuter, écrit pour l'appli.
droite = {
  g'2 g'4 b' | b' a' b' a' | g'2 g'4 b' | b' a' b'2 |
  b'2 b'4 a' | g' b' d'' b' | d''2 d''4 b' | g' b' a'2 |
  g'2 g'4 b' | b' a'8 g' b'4 g' | b'2 b'4 a'8 g' | b'4 a' g'2 |
}
gauche = {
  g1 | e | g | d2 g |
  e1 | g | g | e2 d |
  g1 | e | g | d2 g |
}
\score {
  \new PianoStaff <<
    \new Staff = "droite" { \clef treble \key g \major \time 4/4 \droite \bar "|." }
    \new Staff = "gauche" { \clef bass \key g \major \time 4/4 \gauche \bar "|." }
  >>
  \layout { }
}
