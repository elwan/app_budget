# Mobile Expo Scaffold

## Structure
`mobile/App.tsx` – navigation simple entre écrans
`mobile/screens/Projects.tsx` – liste projets via /projects
`mobile/screens/Upload.tsx` – upload facture via expo-document-picker

## Lancement
```bash
cd mobile
npx expo start
```

## API
* `POST /auth/login` {email,password}
* `GET /projects`
* `POST /transactions/{id}/document`

## Notes
* Utilise le backend sur http://localhost:8000 en dev
* Prochaine étape : navigation React Navigation, cache offline
