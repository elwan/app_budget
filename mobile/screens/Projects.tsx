import React, { useEffect, useState } from 'react';
import { View, Text, FlatList, Button } from 'react-native';

export default function ProjectsScreen({ token, onLogout }: any) {
  const [projects, setProjects] = useState<any[]>([]);
  const [txs, setTxs] = useState<any[]>([]);
  const API = 'http://localhost:8000';

  useEffect(() => {
    fetch(`${API}/projects`, { headers: { Authorization: `Bearer ${token}` } })
      .then(r => r.json())
      .then(setProjects);
    fetch(`${API}/transactions`, { headers: { Authorization: `Bearer ${token}` } })
      .then(r => r.json())
      .then(setTxs);
  }, [token]);

  return (
    <View style={{padding:20}}>
      <Text style={{fontSize:20, marginBottom:10}}>Projets</Text>
      <FlatList
        data={projects}
        keyExtractor={i => String(i.id)}
        renderItem={({item}) => (
          <View style={{marginVertical:8}}>
            <Text>{item.name} - {item.remaining_xof} XOF</Text>
          </View>
        )}
      />
      <Text style={{fontSize:18, marginTop:20, marginBottom:10}}>Transactions récentes</Text>
      <FlatList
        data={txs}
        keyExtractor={i => String(i.id)}
        renderItem={({item}) => (
          <View style={{marginVertical:6}}>
            <Text>{item.project} : {item.description} - {item.amount_xof} XOF</Text>
          </View>
        )}
      />
      <Button title="Déconnexion" onPress={onLogout} />
    </View>
  );
}
