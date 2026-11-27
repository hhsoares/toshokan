// static/js/libRequests.js
const { createApp } = Vue;

createApp({
  delimiters: ["[[", "]]"],
  data() {
    return {
      user: JSON.parse(
        sessionStorage.getItem("user") ||
        localStorage.getItem("user") ||
        "null"
      ),
      pendingUsers: [],
    };
  },
  methods: {
    async loadRequests() {
      try {
        const response = await fetch("/users/pending");
        if (!response.ok) throw new Error("Could not load pending accounts");
        this.pendingUsers = await response.json();
      } catch (err) {
        alert("Failed to load requests: " + err.message);
      }
    },

    async approveUser(u) {
      try {
        const res  = await fetch(`/users/approve/${u._id}`, { method: "POST" });
        const body = await res.json();
        if (res.ok) {
          alert(`✔️ ${body.message}`);
        } else {
          alert(`❌ ${body.error || body.message}`);
        }
      } catch (err) {
        alert("Server error: " + err.message);
      } finally {
        this.loadRequests();
      }
    },

    async refuseUser(u) {
      try {
        const res  = await fetch(`/users/refuse/${u._id}`, { method: "POST" });
        const body = await res.json();
        if (res.ok) {
          alert(`✔️ ${body.message}`);
        } else {
          alert(`❌ ${body.error || body.message}`);
        }
      } catch (err) {
        alert("Server error: " + err.message);
      } finally {
        this.loadRequests();
      }
    },

    logout() {
      sessionStorage.removeItem("user");
      localStorage.removeItem("user");
      window.location.href = "/login";
    }
  },

  mounted() {
    if (!this.user) {
      window.location.href = "/login";
      return;
    }
    this.loadRequests();
  }
}).mount("#app");
