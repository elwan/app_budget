import React, { useEffect, useState } from 'react';
import { NavigationContainer } from '@react-navigation/native';
import { createBottomTabNavigator } from '@react-navigation/bottom-tabs';
import { SafeAreaView, Text, View, TextInput, Button, Alert, StyleSheet } from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import ProjectsScreen from './screens/Projects';
import UploadScreen from './screens/Upload';

const API = 'http://localhost:8000';

const Tab = createBottomTabNavigator();

function LoginScreen({ onLogin }: { onLogin: (token: string) => void }) {
  const [email, setEmail] = useState('test@example.com');
  const [password, setPassword] = useState('test123');

  const login = async () => {
    const r = await fetch(`${API}/auth/login`, {
      method: 'POST',
      headers: {'Content-Type':'application/json'},
      body: JSON.stringify({email, password})
    });
    if(r.ok){ const d = await r.json(); onLogin(d.access_token); Alert.alert('Connexion réussie'); }
    else Alert.alert('Erreur login');
  };

  const register = async () => {
    const r = await fetch(`${API}/auth/register`, {
      method: 'POST',
      headers: {'Content-Type':'application/json'},
      body: JSON.stringify({email, password, full_name:'User'})
    });
    if(r.ok){ const d = await r.json(); onLogin(d.access_token); Alert.alert('Inscription réussie'); }
    else Alert.alert('Erreur inscription');
  };

  return (
    <SafeAreaView style={styles.safe}>
      <View style={{padding:20}}>
        <Text style={styles.headerTitle}>Budget App Mobile</Text>
        <TextInput placeholder="Email" value={email} onChangeText={setEmail} style={styles.input} />
        <TextInput placeholder="Password" value={password} onChangeText={setPassword} secureTextEntry style={styles.input} />
        <Button title="Login" onPress={login} />
        <View style={{height:10}} />
        <Button title="Register" onPress={register} />
      </View>
    </SafeAreaView>
  );
}

function AuthenticatedTabs({ token, onLogout }: { token: string; onLogout: () => void }) {
  return (
    <Tab.Navigator screenOptions={{ headerShown: false }}>
      <Tab.Screen name="Projets" options={{ tabBarLabel: 'Projets' }}>
        {() => <ProjectsScreen token={token} onLogout={onLogout} />}
      </Tab.Screen>
      <Tab.Screen name="Upload" options={{ tabBarLabel: 'Upload' }}>
        {() => <UploadScreen token={token} />}
      </Tab.Screen>
    </Tab.Navigator>
  );
}

export default function App() {
  const [token, setToken] = useState<string|null>(null);
  const [offline, setOffline] = useState(false);

  useEffect(()=>{
    AsyncStorage.getItem('token').then(t=>{ if(t) setToken(t); });
  },[]);

  useEffect(()=>{
    if(token) AsyncStorage.setItem('token', token);
    else AsyncStorage.removeItem('token');
  },[token]);

  useEffect(()=>{
    const check = () => setOffline(!navigator.onLine);
    // @ts-ignore
    if (typeof navigator !== 'undefined') {
      check();
    }
  },[]);

  if(!token){
    return <LoginScreen onLogin={setToken} />;
  }

  return (
    <NavigationContainer>
      <AuthenticatedTabs token={token} onLogout={()=>setToken(null)} />
    </NavigationContainer>
  );
}

const styles = StyleSheet.create({
  safe:{flex:1, backgroundColor:'#f8fafc'},
  headerTitle:{color:'#0f172a', fontSize:20, fontWeight:'600', marginBottom:20},
  input:{borderWidth:1, borderColor:'#cbd5e1', marginVertical:8, padding:10, borderRadius:8}
});
