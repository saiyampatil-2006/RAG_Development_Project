/**
 * Earth & Deep Space 3D Particle Visualizer
 * Theme: Black & Ghost White
 * Renders a 3D procedural Earth particle globe with continents, ocean grid, atmospheric cloud layer,
 * and a 3D background starfield with cursor magnetic displacement.
 */

class EarthSpaceParticleEngine {
    constructor(canvasId) {
        this.canvas = document.getElementById(canvasId);
        if (!this.canvas) return;

        this.particleCount = 4500;
        this.starCount = 1800;
        this.earthRadius = 2.5;
        this.basePositions = [];
        this.isLand = [];
        this.originalColors = [];

        this.mouse = { x: 0, y: 0, targetX: 0, targetY: 0, isHovering: false };
        this.time = 0;
        this.dissolveAmount = 0;
        this.targetDissolve = 0;
        this.turbulence = 0.25;

        this.initThree();
        this.createDeepSpaceStarfield();
        this.createEarthParticleGlobe();
        this.createAtmosphereClouds();
        this.addEventListeners();
        this.animate();
    }

    initThree() {
        this.scene = new THREE.Scene();
        this.scene.fog = new THREE.FogExp2(0x000000, 0.015);

        this.camera = new THREE.PerspectiveCamera(
            60,
            window.innerWidth / window.innerHeight,
            0.1,
            1000
        );
        this.camera.position.z = 6.2;

        this.renderer = new THREE.WebGLRenderer({
            canvas: this.canvas,
            alpha: true,
            antialias: true,
            powerPreference: "high-performance"
        });
        this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
        this.renderer.setSize(window.innerWidth, window.innerHeight);

        // Lighting for 3D depth atmosphere
        const ambientLight = new THREE.AmbientLight(0xffffff, 0.8);
        this.scene.add(ambientLight);

        const ghostLight = new THREE.PointLight(0xf8f9fa, 2.5, 30);
        ghostLight.position.set(6, 6, 6);
        this.scene.add(ghostLight);
    }

    // Check if lat (-90 to +90) and lon (-180 to +180) fall into approximate Earth continent bounds
    isPointOnLand(lat, lon) {
        // North America
        if (lat >= 15 && lat <= 75 && lon >= -165 && lon <= -50) return true;
        // South America
        if (lat >= -55 && lat <= 12 && lon >= -80 && lon <= -35) return true;
        // Europe & Asia (Eurasia)
        if (lat >= 10 && lat <= 78 && lon >= -10 && lon <= 180) {
            // Exclude Indian ocean bite & SE Asia gap if needed, but broad continental mass looks great
            if (lat < 10 && lon < 60) return false;
            return true;
        }
        // Africa
        if (lat >= -35 && lat <= 37 && lon >= -18 && lon <= 51) return true;
        // Australia
        if (lat >= -42 && lat <= -10 && lon >= 112 && lon <= 154) return true;
        // Antarctica
        if (lat <= -62) return true;
        // Greenland / Islands
        if (lat >= 60 && lat <= 83 && lon >= -70 && lon <= -10) return true;

        return false;
    }

    createDeepSpaceStarfield() {
        const starGeo = new THREE.BufferGeometry();
        const starPos = new Float32Array(this.starCount * 3);
        const starColors = new Float32Array(this.starCount * 3);

        const ghostWhite = new THREE.Color("#f8f9fa");
        const dimGray = new THREE.Color("#6c757d");

        for (let i = 0; i < this.starCount; i++) {
            // Spread across 3D space cube
            const x = (Math.random() - 0.5) * 80;
            const y = (Math.random() - 0.5) * 80;
            const z = (Math.random() - 0.5) * 80;

            starPos[i * 3] = x;
            starPos[i * 3 + 1] = y;
            starPos[i * 3 + 2] = z;

            // Twinkle color (Ghost White to Dim Gray)
            const c = Math.random() > 0.4 ? ghostWhite : dimGray;
            const factor = 0.4 + Math.random() * 0.6;

            starColors[i * 3] = c.r * factor;
            starColors[i * 3 + 1] = c.g * factor;
            starColors[i * 3 + 2] = c.b * factor;
        }

        starGeo.setAttribute("position", new THREE.BufferAttribute(starPos, 3));
        starGeo.setAttribute("color", new THREE.BufferAttribute(starColors, 3));

        const starMat = new THREE.PointsMaterial({
            size: 0.05,
            vertexColors: true,
            transparent: true,
            opacity: 0.85
        });

        this.starfield = new THREE.Points(starGeo, starMat);
        this.scene.add(this.starfield);
    }

    createEarthParticleGlobe() {
        this.geometry = new THREE.BufferGeometry();
        const positions = new Float32Array(this.particleCount * 3);
        const colors = new Float32Array(this.particleCount * 3);
        const sizes = new Float32Array(this.particleCount);

        const ghostWhite = new THREE.Color("#f8f9fa");
        const pureWhite = new THREE.Color("#ffffff");
        const oceanColor = new THREE.Color("#343a40"); // Dark ghost slate for oceans

        const phi = Math.PI * (3 - Math.sqrt(5)); // Golden angle

        for (let i = 0; i < this.particleCount; i++) {
            const y = 1 - (i / (this.particleCount - 1)) * 2; // -1 to +1
            const radiusAtY = Math.sqrt(1 - y * y);
            const theta = phi * i;

            // Convert to latitude (-90 to +90) & longitude (-180 to +180)
            const lat = Math.asin(y) * (180 / Math.PI);
            const lon = (theta % (Math.PI * 2)) * (180 / Math.PI) - 180;

            const onLand = this.isPointOnLand(lat, lon);
            this.isLand.push(onLand);

            // Land particles elevated slightly above ocean shell
            const r = onLand ? this.earthRadius + 0.04 + (Math.random() - 0.5) * 0.02 : this.earthRadius;

            const x = Math.cos(theta) * radiusAtY * r;
            const z = Math.sin(theta) * radiusAtY * r;
            const py = y * r;

            positions[i * 3] = x;
            positions[i * 3 + 1] = py;
            positions[i * 3 + 2] = z;

            this.basePositions.push({ x, y: py, z });

            // Ghost white for continents, dark slate for oceans
            let col = onLand ? (Math.random() > 0.3 ? ghostWhite.clone() : pureWhite.clone()) : oceanColor.clone();
            
            if (onLand) {
                col.multiplyScalar(0.9 + Math.random() * 0.2);
            } else {
                col.multiplyScalar(0.6 + Math.random() * 0.3);
            }

            colors[i * 3] = col.r;
            colors[i * 3 + 1] = col.g;
            colors[i * 3 + 2] = col.b;

            this.originalColors.push({ r: col.r, g: col.g, b: col.b });
            sizes[i] = onLand ? 0.045 + Math.random() * 0.03 : 0.025;
        }

        this.geometry.setAttribute("position", new THREE.BufferAttribute(positions, 3));
        this.geometry.setAttribute("color", new THREE.BufferAttribute(colors, 3));
        this.geometry.setAttribute("size", new THREE.BufferAttribute(sizes, 1));

        const texture = this.createGlowTexture();

        this.material = new THREE.PointsMaterial({
            size: 0.065,
            vertexColors: true,
            map: texture,
            transparent: true,
            opacity: 0.92,
            blending: THREE.AdditiveBlending,
            depthWrite: false
        });

        this.earthGlobe = new THREE.Points(this.geometry, this.material);
        this.scene.add(this.earthGlobe);
    }

    createAtmosphereClouds() {
        const cloudCount = 800;
        const cloudGeo = new THREE.BufferGeometry();
        const positions = new Float32Array(cloudCount * 3);
        const colors = new Float32Array(cloudCount * 3);

        const cloudRadius = this.earthRadius + 0.22;
        const ghostWhite = new THREE.Color("#e9ecef");

        for (let i = 0; i < cloudCount; i++) {
            const u = Math.random();
            const v = Math.random();
            const theta = u * 2.0 * Math.PI;
            const phi = Math.acos(2.0 * v - 1.0);

            const r = cloudRadius + (Math.random() - 0.5) * 0.08;

            positions[i * 3] = r * Math.sin(phi) * Math.cos(theta);
            positions[i * 3 + 1] = r * Math.sin(phi) * Math.sin(theta);
            positions[i * 3 + 2] = r * Math.cos(phi);

            colors[i * 3] = ghostWhite.r * 0.8;
            colors[i * 3 + 1] = ghostWhite.g * 0.8;
            colors[i * 3 + 2] = ghostWhite.b * 0.8;
        }

        cloudGeo.setAttribute("position", new THREE.BufferAttribute(positions, 3));
        cloudGeo.setAttribute("color", new THREE.BufferAttribute(colors, 3));

        const cloudMat = new THREE.PointsMaterial({
            size: 0.08,
            vertexColors: true,
            map: this.createGlowTexture(),
            transparent: true,
            opacity: 0.35,
            blending: THREE.AdditiveBlending,
            depthWrite: false
        });

        this.cloudLayer = new THREE.Points(cloudGeo, cloudMat);
        this.scene.add(this.cloudLayer);
    }

    createGlowTexture() {
        const canvas = document.createElement("canvas");
        canvas.width = 64;
        canvas.height = 64;
        const ctx = canvas.getContext("2d");

        const gradient = ctx.createRadialGradient(32, 32, 0, 32, 32, 32);
        gradient.addColorStop(0, "rgba(255, 255, 255, 1.0)");
        gradient.addColorStop(0.35, "rgba(248, 249, 250, 0.75)");
        gradient.addColorStop(0.7, "rgba(220, 225, 230, 0.2)");
        gradient.addColorStop(1, "rgba(0, 0, 0, 0)");

        ctx.fillStyle = gradient;
        ctx.fillRect(0, 0, 64, 64);

        const texture = new THREE.Texture(canvas);
        texture.needsUpdate = true;
        return texture;
    }

    addEventListeners() {
        window.addEventListener("resize", () => this.onWindowResize());

        document.addEventListener("mousemove", (e) => {
            this.mouse.targetX = (e.clientX / window.innerWidth) * 2 - 1;
            this.mouse.targetY = -(e.clientY / window.innerHeight) * 2 + 1;
            this.mouse.isHovering = true;
        });

        document.addEventListener("mouseleave", () => {
            this.mouse.isHovering = false;
        });

        document.addEventListener("touchmove", (e) => {
            if (e.touches.length > 0) {
                this.mouse.targetX = (e.touches[0].clientX / window.innerWidth) * 2 - 1;
                this.mouse.targetY = -(e.touches[0].clientY / window.innerHeight) * 2 + 1;
                this.mouse.isHovering = true;
            }
        });
    }

    onWindowResize() {
        this.camera.aspect = window.innerWidth / window.innerHeight;
        this.camera.updateProjectionMatrix();
        this.renderer.setSize(window.innerWidth, window.innerHeight);
    }

    triggerDissolve() {
        this.targetDissolve = 1.3;
        setTimeout(() => {
            this.targetDissolve = 0.0;
        }, 1400);
    }

    triggerPulse() {
        let pulseTime = 0;
        const interval = setInterval(() => {
            pulseTime += 0.1;
            this.turbulence = 0.25 + Math.sin(pulseTime) * 0.45;
            if (pulseTime > Math.PI * 2) {
                clearInterval(interval);
                this.turbulence = 0.25;
            }
        }, 30);
    }

    animate() {
        requestAnimationFrame(() => this.animate());

        this.time += 0.01;

        this.mouse.x += (this.mouse.targetX - this.mouse.x) * 0.05;
        this.mouse.y += (this.mouse.targetY - this.mouse.y) * 0.05;

        this.dissolveAmount += (this.targetDissolve - this.dissolveAmount) * 0.08;

        // Earth globe natural rotation around axis
        this.earthGlobe.rotation.y = this.time * 0.1;
        this.earthGlobe.rotation.x = 0.2 + Math.sin(this.time * 0.05) * 0.05;

        // Cloud layer rotates slightly faster for atmospheric motion
        this.cloudLayer.rotation.y = this.time * 0.14;
        this.cloudLayer.rotation.x = 0.2;

        // Starfield gentle rotation
        this.starfield.rotation.y = this.time * 0.015;

        // Cursor tilt response
        this.earthGlobe.rotation.y += this.mouse.x * 0.03;
        this.earthGlobe.rotation.x -= this.mouse.y * 0.03;

        const positions = this.geometry.attributes.position.array;
        const colors = this.geometry.attributes.color.array;

        const mouse3D = new THREE.Vector3(
            this.mouse.x * 3.6,
            this.mouse.y * 3.6,
            0.5
        );

        for (let i = 0; i < this.particleCount; i++) {
            const base = this.basePositions[i];
            const idx = i * 3;

            // Fluid atmospheric wave turbulence
            const waveX = Math.sin(base.y * 3.0 + this.time * 2.0) * 0.08 * this.turbulence;
            const waveY = Math.cos(base.x * 3.0 + this.time * 2.2) * 0.08 * this.turbulence;
            const waveZ = Math.sin(base.z * 3.0 + this.time * 1.8) * 0.08 * this.turbulence;

            let tx = base.x + waveX;
            let ty = base.y + waveY;
            let tz = base.z + waveZ;

            const pVec = new THREE.Vector3(positions[idx], positions[idx + 1], positions[idx + 2]);
            const dist = pVec.distanceTo(mouse3D);

            if (dist < 2.3 && this.mouse.isHovering) {
                const force = (1.0 - dist / 2.3) * 0.85;
                const dir = pVec.clone().sub(mouse3D).normalize();

                tx += dir.x * force;
                ty += dir.y * force;
                tz += dir.z * force;

                // Ghost white flare on cursor hover
                colors[idx] = Math.min(1.0, this.originalColors[i].r + force * 0.8);
                colors[idx + 1] = Math.min(1.0, this.originalColors[i].g + force * 0.8);
                colors[idx + 2] = Math.min(1.0, this.originalColors[i].b + force * 0.8);
            } else {
                colors[idx] += (this.originalColors[i].r - colors[idx]) * 0.05;
                colors[idx + 1] += (this.originalColors[i].g - colors[idx + 1]) * 0.05;
                colors[idx + 2] += (this.originalColors[i].b - colors[idx + 2]) * 0.05;
            }

            // Dissolve explosion effect
            if (this.dissolveAmount > 0.01) {
                const angle = Math.atan2(base.y, base.x) + i;
                const explosionDist = this.dissolveAmount * (1.8 + Math.sin(i * 47) * 1.4);
                tx += Math.cos(angle) * explosionDist;
                ty += Math.sin(angle) * explosionDist;
                tz += (Math.random() - 0.5) * explosionDist;
            }

            positions[idx] += (tx - positions[idx]) * 0.08;
            positions[idx + 1] += (ty - positions[idx + 1]) * 0.08;
            positions[idx + 2] += (tz - positions[idx + 2]) * 0.08;
        }

        this.geometry.attributes.position.needsUpdate = true;
        this.geometry.attributes.color.needsUpdate = true;

        this.renderer.render(this.scene, this.camera);
    }
}

document.addEventListener("DOMContentLoaded", () => {
    window.particleEngine = new EarthSpaceParticleEngine("bgCanvas");
});
