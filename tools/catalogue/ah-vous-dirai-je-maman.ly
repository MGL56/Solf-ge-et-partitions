\version "2.24.0"
% Ah ! vous dirai-je, maman, air traditionnel. Arrangement pour débuter, écrit pour l'appli.
droite = {
  c'4 c' g' g' | a' a' g'2 | f'4 f' e' e' | d' d' c'2 |
  g'4 g' f' f' | e' e' d'2 | g'4 g' f' f' | e' e' d'2 |
  c'4 c' g' g' | a' a' g'2 | f'4 f' e' e' | d' d' c'2 |
}
gauche = {
  c2 e | f e | d c | g c |
  e d | c g | e d | c g |
  c e | f e | d c | g c |
}
\score {
  \new PianoStaff <<
    \new Staff = "droite" { \clef treble \key c \major \time 4/4 \droite \bar "|." }
    \new Staff = "gauche" { \clef bass \key c \major \time 4/4 \gauche \bar "|." }
  >>
  \layout { }
}
