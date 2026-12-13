import React, { useState } from 'react';
import { View, Text, Button, Alert } from 'react-native';
import * as DocumentPicker from 'expo-document-picker';

export default function UploadScreen({ token }: any) {
  const [tid, setTid] = useState('1');
  const API = 'http://localhost:8000';

  const pick = async () => {
    const res = await DocumentPicker.getDocumentAsync({type:'*/*'});
    if(res.canceled) return;
    const file = res.assets?.[0];
    if(!file) return;
    // Simple upload via fetch FormData
    const form = new FormData();
    form.append('file', { uri: file.uri, name: file.name, type: file.mimeType || 'application/octet-stream' });
    const r = await fetch(`${API}/transactions/${tid}/document`, {
      method:'POST',
      headers:{ Authorization: `Bearer ${token}` },
      body: form
    });
    if(r.ok) Alert.alert('Upload réussi');
    else Alert.alert('Erreur upload');
  };

  return (
    <View style={{padding:20}}>
      <Text style={{fontSize:20, marginBottom:10}}>Upload Facture</Text>
      <Text>Transaction ID: {tid}</Text>
      <Button title="Choisir fichier" onPress={pick} />
    </View>
  );
}
