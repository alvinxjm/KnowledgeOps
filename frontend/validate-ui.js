#!/usr/bin/env node

/**
 * Simple UI validation script for KnowledgeOps in a Box
 * Tests basic functionality and reports issues
 */

const axios = require('axios');

const API_BASE = 'http://localhost:8000';
const FRONTEND_BASE = 'http://localhost:3000';

async function validateBackend() {
  console.log('🔍 Validating Backend...');
  
  try {
    // Test health endpoint
    const health = await axios.get(`${API_BASE}/health`);
    console.log('✅ Backend health check passed');
    
    // Test authentication
    const auth = await axios.post(`${API_BASE}/auth/login`, {
      username: 'admin',
      password: 'admin'
    });
    
    if (auth.data.access_token) {
      console.log('✅ Authentication works');
      
      // Test workspaces endpoint
      const workspaces = await axios.get(`${API_BASE}/workspaces`, {
        headers: { Authorization: `Bearer ${auth.data.access_token}` }
      });
      
      console.log(`✅ Workspaces API works (${workspaces.data.length} workspaces found)`);
      
      if (workspaces.data.length > 0) {
        // Test chat sessions endpoint
        const workspace = workspaces.data[0];
        const sessions = await axios.get(`${API_BASE}/chat/sessions/${workspace.id}`, {
          headers: { Authorization: `Bearer ${auth.data.access_token}` }
        });
        
        console.log(`✅ Chat API works (${sessions.data.length} sessions found)`);
      }
      
    } else {
      console.log('❌ Authentication failed');
    }
    
  } catch (error) {
    console.log(`❌ Backend error: ${error.message}`);
    if (error.response) {
      console.log(`   Status: ${error.response.status}`);
      console.log(`   Data: ${JSON.stringify(error.response.data)}`);
    }
  }
}

async function validateFrontend() {
  console.log('\n🔍 Validating Frontend...');
  
  try {
    const response = await axios.get(FRONTEND_BASE);
    
    if (response.status === 200) {
      console.log('✅ Frontend is accessible');
      
      // Check if it contains expected content
      const html = response.data;
      if (html.includes('KnowledgeOps')) {
        console.log('✅ Frontend content looks correct');
      } else {
        console.log('⚠️  Frontend content may be incorrect');
      }
    } else {
      console.log(`❌ Frontend returned status ${response.status}`);
    }
    
  } catch (error) {
    console.log(`❌ Frontend error: ${error.message}`);
  }
}

async function validateOllama() {
  console.log('\n🔍 Validating Ollama...');
  
  try {
    // Test if Ollama is running
    const response = await axios.get('http://localhost:11434/api/tags');
    
    if (response.data && response.data.models) {
      const models = response.data.models;
      const hasLlama = models.some(m => m.name.includes('llama3.1:8b'));
      const hasEmbed = models.some(m => m.name.includes('nomic-embed-text'));
      
      console.log(`✅ Ollama is running (${models.length} models found)`);
      
      if (hasLlama) {
        console.log('✅ llama3.1:8b model is available');
      } else {
        console.log('❌ llama3.1:8b model is missing');
      }
      
      if (hasEmbed) {
        console.log('✅ nomic-embed-text model is available');
      } else {
        console.log('❌ nomic-embed-text model is missing');
      }
      
    } else {
      console.log('⚠️  Ollama response format unexpected');
    }
    
  } catch (error) {
    console.log(`❌ Ollama error: ${error.message}`);
    console.log('   Make sure Ollama is running: ollama serve');
  }
}

async function main() {
  console.log('🚀 KnowledgeOps in a Box - UI Validation\n');
  
  await validateBackend();
  await validateFrontend();
  await validateOllama();
  
  console.log('\n📋 Validation Summary:');
  console.log('   - Check the results above for any ❌ or ⚠️  items');
  console.log('   - All ✅ items indicate working functionality');
  console.log('   - If backend/frontend are working, test the UI manually');
  console.log('\n🔗 Quick Links:');
  console.log(`   Frontend: ${FRONTEND_BASE}`);
  console.log(`   Backend API: ${API_BASE}`);
  console.log(`   Backend Health: ${API_BASE}/health`);
}

main().catch(console.error);