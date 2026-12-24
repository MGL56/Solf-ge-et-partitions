\version "2.24.0"
% Ode à la joie, thème de la 9e symphonie de Beethoven. Arrangement pour débuter, écrit pour l'appli.
droite = {
  e'4 e' f' g' | g' f' e' d' | c' c' d' e' | e'4. d'8 d'2 |
  e'4 e' f' g' | g' f' e' d' | c' c' d' e' | d'4. c'8 c'2 |
  d'4 d' e' c' | d' e'8 f' e'4 c' | d' e'8 f' e'4 d' | c' d' g2 |
  e'4 e' f' g' | g' f' e' d' | c' c' d' e' | d'4. c'8 c'2 |
}
gauche = {
  c1 | g | c | c2 g |
  c1 | g | c | g2 c |
  g1 | g | g | R |
  c1 | g | c | g2 c |
}
\score {
  \new PianoStaff <<
    \new Staff = "droite" { \clef treble \key c \major \time 4/4 \droite \bar "|." }
    \new Staff = "gauche" { \clef bass \key c \major \time 4/4 \gauche \bar "|." }
  >>
  \layout { }
}
