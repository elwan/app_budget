# UX Design – Budget App

## Vision
Interface francophone claire, strict franc, multi-projets/multi-devises USD/EUR/XOF, upload factures, contrôle RBAC.

## Structure
- Header fixe : logo Budget App + toggle dark mode
- Sidebar : Navigation, Dashboard, Projets, Transactions, Rapports, Documents
- Main content responsive

## Dashboard
- 3 cards KPI : Total budget, Total dépensé, Déficit
- Bar chart Recharts : Restant par projet
- Liste projets filtrable + export CSV
- Section upload facture : sélection Transaction ID, drag & drop, liste documents

## Transactions
- Filtre texte description/projet
- Table paginée 10 lignes : ID, Description, Montant XOF, Date, Projet
- Pagination Précédent/Suivant + export CSV
- Actions : voir documents

## Thème
- Light : slate-50 / white / slate-900
- Dark : slate-900 / slate-800 / slate-100
- Couleurs accent : #0ea5e9
- Typo système, bordures arrondies xl, ombres douces

## Composants clés
- Cards KPI avec bordure et ombre
- Table avec hover
- Boutons primaires slate-900
- Inputs border rounded

## Mobile
Scaffold Expo, navigation bottom tabs, même design system Tailwind.

## Mockup
Voir `ux_mockup.png`

## Prochaines améliorations
- Filtres avancés date/montant avec date picker
- Badges statut projet avec couleurs
- Graphique dépenses mensuelles et par catégorie
- Mode offline PWA avec service worker
- Accessibilité ARIA labels et contrastes WCAG AA
- Notifications rate limit via headers X-RateLimit-* affichées dans UI
