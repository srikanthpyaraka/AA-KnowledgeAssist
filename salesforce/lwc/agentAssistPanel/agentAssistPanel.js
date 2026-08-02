import { LightningElement, api, track } from 'lwc';
import initializeSession from '@salesforce/apex/AgentAssistCTIController.initializeSession';

export default class AgentAssistPanel extends LightningElement {
    @api ucid;
    @api ani;
    @api dnis;

    @track conversationId;
    @track suggestions = [];
    @track isConnected = false;

    socket;

    connectedCallback() {
        if (this.ucid) {
            this.startSession();
        }
    }

    async startSession() {
        try {
            const response = await initializeSession({ 
                ucid: this.ucid, 
                ani: this.ani, 
                dnis: this.dnis 
            });

            if (response.status === 'SUCCESS') {
                this.conversationId = response.conversation_id;
                this.connectWebSocket(response.ticket);
            }
        } catch (error) {
            console.error('Failed to initialize CTI session:', error);
        }
    }

    connectWebSocket(ticket) {
        const wsUrl = `wss://agent-assist.adt.com/ws/agent-stream?ticket=${ticket}`;
        this.socket = new WebSocket(wsUrl);

        this.socket.onopen = () => {
            this.isConnected = true;
            console.log('Agent Assist WebSocket connected successfully.');
        };

        this.socket.onmessage = (event) => {
            const data = JSON.parse(event.data);
            if (data.event_type === 'PROACTIVE_SUGGESTION') {
                this.suggestions = [...data.payload, ...this.suggestions];
            }
        };

        this.socket.onclose = () => {
            this.isConnected = false;
            console.log('Agent Assist WebSocket connection closed.');
        };

        this.socket.onerror = (error) => {
            console.error('WebSocket Error:', error);
        };
    }
}
