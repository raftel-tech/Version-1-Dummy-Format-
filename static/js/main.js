// SocietyBuilder AI - Main JavaScript

const TYPEWRITER_SPEED = 18; // milliseconds per character

// Markdown Renderer (uses marked + DOMPurify loaded via CDN)
function renderMarkdown(text) {
    if (!text) return '';
    if (typeof marked === 'undefined' || typeof DOMPurify === 'undefined') {
        // Fallback: basic newline formatting
        return `<p>${text.replace(/\n/g, '<br>')}</p>`;
    }
    const html = marked.parse(text, { breaks: true, gfm: true });
    return DOMPurify.sanitize(html, { ADD_ATTR: ['target'] });
}

// Typewriter helper (works with HTML by writing tags instantly)
function typewriteHTML(element, html, speed = TYPEWRITER_SPEED) {
    if (!element) return;

    stopTypewriter(element);

    let index = 0;
    const length = html.length;
    element.innerHTML = '';

    const step = () => {
        if (index >= length) {
            clearInterval(element._typewriterInterval);
            element._typewriterInterval = null;
            element.innerHTML = html;
            return;
        }

        if (html[index] === '<') {
            const closeIndex = html.indexOf('>', index);
            if (closeIndex === -1) {
                element.innerHTML += html.slice(index);
                index = length;
            } else {
                element.innerHTML += html.slice(index, closeIndex + 1);
                index = closeIndex + 1;
            }
        } else if (html[index] === '&') {
            const semiIndex = html.indexOf(';', index);
            if (semiIndex === -1) {
                element.innerHTML += html[index];
                index += 1;
            } else {
                element.innerHTML += html.slice(index, semiIndex + 1);
                index = semiIndex + 1;
            }
        } else {
            element.innerHTML += html[index];
            index += 1;
        }
    };

    element._typewriterInterval = setInterval(step, speed);
}

function stopTypewriter(element) {
    if (element && element._typewriterInterval) {
        clearInterval(element._typewriterInterval);
        element._typewriterInterval = null;
    }
}

// Theme Toggle
function toggleTheme() {
    document.body.classList.toggle('light-theme');
    const icon = document.querySelector('.theme-toggle i');
    icon.classList.toggle('fa-moon');
    icon.classList.toggle('fa-sun');
}

// Run Query
async function runQuery() {
    const query = document.getElementById('queryInput').value;
    if (!query.trim()) {
        alert('Please enter a query');
        return;
    }

    const resultsArea = document.getElementById('resultsArea');
    const answerContent = document.getElementById('answerContent');
    const sourcesContent = document.getElementById('sourcesContent');

    // Show loading
    resultsArea.style.display = 'block';
    stopTypewriter(answerContent);
    answerContent.innerHTML = '<div class="loading"><i class="fas fa-spinner fa-spin"></i> Generating answer...</div>';
    sourcesContent.innerHTML = '';

    try {
        const response = await fetch('/api/query', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                query: query,
                refresh_web: false
            })
        });

        const data = await response.json();

        if (data.success) {
            // Display answer with typing animation
            const renderedAnswer = renderMarkdown(data.answer);
            typewriteHTML(answerContent, renderedAnswer);

            // Display sources
            if (data.sources && data.sources.length > 0) {
                sourcesContent.innerHTML = '<h4><i class="fas fa-link"></i> Sources</h4>';
                data.sources.forEach(source => {
                    const sourceCard = document.createElement('div');
                    sourceCard.className = 'source-card';

                    let sourceHTML = `<strong>${source.label}</strong>`;

                    if (source.type === 'internal') {
                        if (source.reel_url) {
                            sourceHTML += `<a href="${source.reel_url}" target="_blank"><i class="fas fa-video"></i> Watch Reel</a>`;
                        }
                        if (source.profile_url) {
                            sourceHTML += `<a href="${source.profile_url}" target="_blank"><i class="fas fa-user"></i> View Profile</a>`;
                        }
                        if (source.creator) {
                            sourceHTML += `<p><i class="fas fa-user-circle"></i> Creator: ${source.creator}</p>`;
                        }
                    } else if (source.url) {
                        sourceHTML += `<a href="${source.url}" target="_blank"><i class="fas fa-external-link-alt"></i> Visit Website</a>`;
                    }

                    sourceCard.innerHTML = sourceHTML;
                    sourcesContent.appendChild(sourceCard);
                });
            }

            // Scroll to results
            resultsArea.scrollIntoView({ behavior: 'smooth' });
        } else {
            stopTypewriter(answerContent);
            answerContent.innerHTML = `<p style="color: var(--danger-color);">Error: ${data.error}</p>`;
        }
    } catch (error) {
        console.error('Query error:', error);
        stopTypewriter(answerContent);
        answerContent.innerHTML = `<p style="color: var(--danger-color);">Error: ${error.message}</p>`;
    }
}

// Quick Query Actions
function quickQuery(type) {
    const queries = {
        'd2c': 'What are the top D2C brands discussed by Anurag Trivedi?',
        'funding': 'Explain startup funding rounds and strategies according to Anurag',
        'mistakes': 'What are common mistakes startups make according to Anurag\'s content?',
        'trends': 'What are the latest trends in the Indian startup ecosystem?'
    };

    document.getElementById('queryInput').value = queries[type] || '';
    runQuery();
}

// Chat Functions
function openChat(personaName) {
    const modal = document.getElementById('chatModal');
    document.getElementById('chatPersonaName').textContent = `Chat with ${personaName} AI`;
    modal.classList.add('active');
}

function closeChat() {
    const modal = document.getElementById('chatModal');
    modal.classList.remove('active');
}

async function sendChatMessage() {
    const input = document.getElementById('chatInput');
    const sendButton = document.querySelector('.chat-input-container button');
    const message = input.value.trim();

    if (!message) return;

    const messagesContainer = document.getElementById('chatMessages');

    // Disable input while processing
    input.disabled = true;
    sendButton.disabled = true;

    // Add user message
    const userMessage = createChatMessage(message, 'user');
    messagesContainer.appendChild(userMessage);
    input.value = '';

    // Scroll to bottom with smooth animation
    setTimeout(() => {
        messagesContainer.scrollTop = messagesContainer.scrollHeight;
    }, 100);

    // Show typing indicator (ChatGPT style)
    const typingIndicator = createTypingIndicator();
    messagesContainer.appendChild(typingIndicator);
    messagesContainer.scrollTop = messagesContainer.scrollHeight;

    try {
        const response = await fetch('/api/chat', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({ message: message })
        });

        const data = await response.json();

        // Remove typing indicator
        messagesContainer.removeChild(typingIndicator);

        if (data.success) {
            const aiMessage = createChatMessage(data.response, 'ai', { animate: true });
            messagesContainer.appendChild(aiMessage);
        } else {
            const errorMessage = createChatMessage('Sorry, I encountered an error. Please try again.', 'ai');
            messagesContainer.appendChild(errorMessage);
        }

        // Smooth scroll to bottom
        setTimeout(() => {
            messagesContainer.scrollTop = messagesContainer.scrollHeight;
        }, 100);
    } catch (error) {
        console.error('Chat error:', error);
        messagesContainer.removeChild(typingIndicator);
        const errorMessage = createChatMessage('Sorry, I encountered an error connecting to the server. Please try again.', 'ai');
        messagesContainer.appendChild(errorMessage);
        messagesContainer.scrollTop = messagesContainer.scrollHeight;
    } finally {
        // Re-enable input
        input.disabled = false;
        sendButton.disabled = false;
        input.focus();
    }
}

function createChatMessage(text, type, options = {}) {
    const messageDiv = document.createElement('div');
    messageDiv.className = `chat-message ${type}-message`;

    const avatar = document.createElement('div');
    avatar.className = 'message-avatar';
    avatar.innerHTML = type === 'user' ? '<i class="fas fa-user"></i>' : '<i class="fas fa-robot"></i>';

    const content = document.createElement('div');
    content.className = 'message-content markdown-body';

    const rendered = renderMarkdown(text);
    if (options.animate) {
        requestAnimationFrame(() => typewriteHTML(content, rendered, options.speed || TYPEWRITER_SPEED));
    } else {
        content.innerHTML = rendered;
    }

    messageDiv.appendChild(avatar);
    messageDiv.appendChild(content);

    return messageDiv;
}

function createTypingIndicator() {
    const messageDiv = document.createElement('div');
    messageDiv.className = 'chat-message ai-message typing-message';

    const avatar = document.createElement('div');
    avatar.className = 'message-avatar';
    avatar.innerHTML = '<i class="fas fa-robot"></i>';

    const content = document.createElement('div');
    content.className = 'message-content';
    content.innerHTML = '<div class="typing-indicator"><span></span><span></span><span></span></div>';

    messageDiv.appendChild(avatar);
    messageDiv.appendChild(content);

    return messageDiv;
}

function handleChatEnter(event) {
    if (event.key === 'Enter') {
        sendChatMessage();
    }
}

// Navigation
document.querySelectorAll('.nav-link').forEach(link => {
    link.addEventListener('click', (e) => {
        const targetId = link.getAttribute('href');
        if (!targetId || !targetId.startsWith('#')) {
            return;
        }
        e.preventDefault();
        document.querySelectorAll('.nav-link').forEach(l => l.classList.remove('active'));
        link.classList.add('active');

        const targetSection = document.querySelector(targetId);
        if (targetSection) {
            targetSection.scrollIntoView({ behavior: 'smooth' });
        }
    });
});

// Allow Enter key for query input
document.getElementById('queryInput')?.addEventListener('keypress', (e) => {
    if (e.key === 'Enter') {
        runQuery();
    }
});

// Close modal when clicking outside
document.getElementById('chatModal')?.addEventListener('click', (e) => {
    if (e.target.id === 'chatModal') {
        closeChat();
    }
});

// Load initial stats
async function loadStats() {
    try {
        const response = await fetch('/api/stats');
        const data = await response.json();

        if (data.success) {
            console.log('System Stats:', data.stats);
            console.log('Services:', data.services);
        }
    } catch (error) {
        console.error('Error loading stats:', error);
    }
}

// Initialize
document.addEventListener('DOMContentLoaded', () => {
    loadStats();
    console.log('SocietyBuilder AI initialized');
});

