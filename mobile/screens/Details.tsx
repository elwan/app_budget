import React from 'react';
import { View, Text, StyleSheet } from 'react-native';

export default function DetailsScreen() {
  return (
    <View style={styles.container}>
      <Text style={styles.title}>Détails Projet</Text>
      <Text>Écran en construction – cache offline à venir</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  container:{flex:1, padding:20},
  title:{fontSize:20, marginBottom:10}
});
