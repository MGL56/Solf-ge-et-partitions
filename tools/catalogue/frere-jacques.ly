\version "2.24.0"
% Frère Jacques, air traditionnel. Arrangement pour débuter, écrit pour l'appli.
droite = {
  % la main droite seule, puis avec la main gauche
  \repeat unfold 2 {
    c'4 d' e' c' | c' d' e' c' | e' f' g'2 | e'4 f' g'2 |
    g'8 a' g' f' e'4 c' | g'8 a' g' f' e'4 c' | c' g c'2 | c'4 g c'2 |
  }
}
gauche = {
  R1*8 |
  c1 | c | c | c | c2 e | c e | c4 r c2 | c4 r c2 |
}
\score {
  \new PianoStaff <<
    \new Staff = "droite" { \clef treble \key c \major \time 4/4 \droite \bar "|." }
    \new Staff = "gauche" { \clef bass \key c \major \time 4/4 \gauche \bar "|." }
  >>
  \layout { }
}
