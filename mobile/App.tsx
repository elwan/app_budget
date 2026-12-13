import React, { useState, useEffect } from 'react';
import { SafeAreaView, Text, View, TextInput, Button, Alert } from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import ProjectsScreen from './screens/Projects';
import UploadScreen from './screens/Upload';

const API = 'http://localhost:8000';

export default function App() {
  const [email, setEmail] = useState('test@example.com');
  const [password, setPassword] = useState('test123');
  const [token, setToken] = useState<string|null>(null);
  const [tab, setTab] = useState<'projects'|'upload'>('projects');

  useEffect(()=>{
    AsyncStorage.getItem('token').then(t=>{ if(t) setToken(t); });
  },[]);

  useEffect(()=>{
    if(token) AsyncStorage.setItem('token', token);
    else AsyncStorage.removeItem('token');
  },[token]);

  const login = async () => {
    const r = await fetch(`${API}/auth/login`, {
      method: 'POST',
      headers: {'Content-Type':'application/json'},
      body: JSON.stringify({email, password})
    });
    if(r.ok){ const d = await r.json(); setToken(d.access_token); Alert.alert('Connexion réussie'); }
    else Alert.alert('Erreur login');
  };

  const fetchMe = async () => {
    if(!token) return;
    const r = await fetch(`${API}/me`, {headers:{Authorization:`Bearer ${token}`}});
    if(r.ok){ const u = await r.json(); Alert.alert('Profil', `${u.full_name} - ${u.email}`); }
  };

  const register = async () => {
    const r = await fetch(`${API}/auth/register`, {
      method: 'POST',
      headers: {'Content-Type':'application/json'},
      body: JSON.stringify({email, password, full_name:'User'})
    });
    if(r.ok){ const d = await r.json(); setToken(d.access_token); Alert.alert('Inscription réussie'); }
    else Alert.alert('Erreur inscription');
  };

  if(token){
    return (
      <SafeAreaView>
        <View style={{padding:20}}>
          <Text style={{fontSize:22, marginBottom:10}}>Budget App Mobile</Text>
          <View style={{flexDirection:'row', marginBottom:10}}>
            <Button title="Projets" onPress={()=>setTab('projects')} />
            <View style={{width:10}} />
            <Button title="Upload" onPress={()=>setTab('upload')} />
          </View>
          {tab==='projects' ? <ProjectsScreen token={token} onLogout={()=>setToken(null)} /> : <UploadScreen token={token} />}
        </View>
      </SafeAreaView>
    );
  }

  return (
    <SafeAreaView>
      <View style={{padding:20}}>
        <Text>Budget App Mobile</Text>
        <TextInput placeholder="Email" value={email} onChangeText={setEmail} style={{borderWidth:1,marginVertical:8}} />
        <TextInput placeholder="Password" value={password} onChangeText={setPassword} secureTextEntry style={{borderWidth:1,marginVertical:8}} />
        <Button title="Login" onPress={login} />
        <View style={{height:10}} />
        <Button title="Register" onPress={register} />
      </View>
    </SafeAreaView>
  );
}
