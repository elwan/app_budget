import React, { useEffect, useState, useMemo } from 'react';
import { View, Text, FlatList, Button, StyleSheet, TextInput } from 'react-native';

export default function ProjectsScreen({ token, onLogout }: any) {
  const [projects, setProjects] = useState<any[]>([]);
  const [txs, setTxs] = useState<any[]>([]);
  const [query, setQuery] = useState('');
  const API = 'http://localhost:8000';

  useEffect(() => {
    fetch(`${API}/projects`, { headers: { Authorization: `Bearer ${token}` } })
      .then(r => r.json())
      .then(setProjects);
    fetch(`${API}/transactions`, { headers: { Authorization: `Bearer ${token}` } })
      .then(r => r.json())
      .then(setTxs);
  }, [token]);

  const statusColor = (s:string|null) => {
    if(!s) return '#64748b';
    const m:Record<string,string> = { active:'#16a34a', paused:'#eab308', closed:'#dc2626' };
    return m[s.toLowerCase()] || '#64748b';
  };

  const filteredProjects = useMemo(() =>
    projects.filter(p => p.name.toLowerCase().includes(query.toLowerCase())),
  [projects, query]);

  return (
    <View style={styles.container}>
      <Text style={styles.title}>Projets</Text>
      <TextInput placeholder="Rechercher projet" value={query} onChangeText={setQuery} style={styles.input} />
      <FlatList
        data={filteredProjects}
        keyExtractor={i => String(i.id)}
        renderItem={({item}) => (
          <View style={styles.card}>
            <Text style={styles.name}>{item.name}</Text>
            <Text>Restant: {item.remaining_xof} XOF</Text>
            <View style={[styles.badge, {backgroundColor: statusColor(item.status)}]}>
              <Text style={styles.badgeText}>{item.status || '—'}</Text>
            </View>
          </View>
        )}
      />
      <Text style={{fontSize:18, marginTop:20, marginBottom:10}}>Transactions récentes</Text>
      <FlatList
        data={txs.slice(0,10)}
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

const styles = StyleSheet.create({
  container:{padding:20},
  title:{fontSize:20, marginBottom:10},
  input:{borderWidth:1, borderColor:'#cbd5e1', marginBottom:10, padding:10, borderRadius:8},
  card:{marginVertical:8, padding:10, backgroundColor:'#f1f5f9', borderRadius:8},
  name:{fontWeight:'600'},
  badge:{alignSelf:'flex-start', paddingHorizontal:8, paddingVertical:2, borderRadius:6, marginTop:4},
  badgeText:{color:'#fff', fontSize:12}
});
