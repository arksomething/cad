import {
  AmbientLight,
  Box3,
  Color,
  DirectionalLight,
  GridHelper,
  Group,
  LoadingManager,
  Mesh,
  MeshStandardMaterial,
  Object3D,
  PerspectiveCamera,
  Quaternion,
  Raycaster,
  Scene,
  Sphere,
  Vector2,
  Vector3,
  WebGLRenderer,
} from 'three'
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js'
import { TransformControls } from 'three/examples/jsm/controls/TransformControls.js'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'
import { STLLoader } from 'three/examples/jsm/loaders/STLLoader.js'

interface ObjectTransformSnapshot {
  position: Vector3
  quaternion: Quaternion
  scale: Vector3
}

export class CadViewer {
  private readonly container: HTMLElement
  private readonly renderer: WebGLRenderer
  private readonly scene: Scene
  private readonly camera: PerspectiveCamera
  private readonly controls: OrbitControls
  private readonly transformControls: TransformControls
  private readonly transformControlsHelper: Object3D
  private readonly displayRoot: Group
  private readonly stlLoader: STLLoader
  private readonly gltfLoader: GLTFLoader
  private readonly resizeObserver: ResizeObserver
  private readonly raycaster = new Raycaster()
  private readonly pointer = new Vector2()
  private readonly originalTransforms = new Map<Object3D, ObjectTransformSnapshot>()
  private interactiveRoot: Object3D | null = null
  private manipulationEnabled = false
  private onPointerDownBound: (event: PointerEvent) => void

  constructor(container: HTMLElement) {
    this.container = container
    this.scene = new Scene()
    this.scene.background = new Color('#ebe5d7')

    this.camera = new PerspectiveCamera(45, 1, 0.1, 5000)
    this.camera.up.set(0, 0, 1)
    this.camera.position.set(180, -160, 120)

    this.renderer = new WebGLRenderer({ antialias: true })
    this.renderer.setPixelRatio(window.devicePixelRatio)
    this.container.appendChild(this.renderer.domElement)

    this.controls = new OrbitControls(this.camera, this.renderer.domElement)
    this.controls.enableDamping = false
    this.controls.target.set(0, 0, 0)

    this.transformControls = new TransformControls(this.camera, this.renderer.domElement)
    this.transformControls.setMode('translate')
    this.transformControls.setSpace('local')
    this.transformControls.addEventListener('dragging-changed', (event) => {
      this.controls.enabled = !event.value
    })
    this.transformControlsHelper = this.transformControls.getHelper()

    this.displayRoot = new Group()
    this.scene.add(this.displayRoot, this.transformControlsHelper)

    const loadingManager = new LoadingManager()
    this.stlLoader = new STLLoader(loadingManager)
    this.gltfLoader = new GLTFLoader(loadingManager)

    this.onPointerDownBound = (event) => this.handlePointerDown(event)
    this.renderer.domElement.addEventListener('pointerdown', this.onPointerDownBound)

    this.addSceneHelpers()
    this.resizeObserver = new ResizeObserver(() => this.resize())
    this.resizeObserver.observe(this.container)
    this.resize()
    this.renderLoop()
  }

  async loadModel(modelUrl: string, modelFormat: 'glb' | 'stl'): Promise<void> {
    const url = `${modelUrl}${modelUrl.includes('?') ? '&' : '?'}t=${Date.now()}`
    this.transformControls.detach()

    let object: Group | Mesh
    if (modelFormat === 'glb') {
      const gltf = await this.gltfLoader.loadAsync(url)
      gltf.scene.rotation.x = Math.PI / 2
      object = gltf.scene
      this.interactiveRoot = this.resolveInteractiveRoot(gltf.scene)
      this.manipulationEnabled = true
      this.captureOriginalTransforms(this.interactiveRoot)
    } else {
      const geometry = await this.stlLoader.loadAsync(url)
      geometry.computeVertexNormals()
      object = new Mesh(
        geometry,
        new MeshStandardMaterial({
          color: '#7c8f8d',
          metalness: 0.08,
          roughness: 0.7,
        }),
      )
      this.interactiveRoot = null
      this.manipulationEnabled = false
      this.originalTransforms.clear()
      this.transformControls.detach()
    }

    this.displayRoot.clear()
    this.displayRoot.add(object)
    this.centerAndFrame(object)
  }

  canManipulateParts(): boolean {
    return this.manipulationEnabled
  }

  resetAssemblyTransforms(): void {
    for (const [object, snapshot] of this.originalTransforms) {
      object.position.copy(snapshot.position)
      object.quaternion.copy(snapshot.quaternion)
      object.scale.copy(snapshot.scale)
      object.updateMatrix()
      object.updateMatrixWorld(true)
    }

    this.transformControls.detach()
  }

  dispose(): void {
    this.resizeObserver.disconnect()
    this.controls.dispose()
    this.transformControls.dispose()
    this.renderer.domElement.removeEventListener('pointerdown', this.onPointerDownBound)
    this.renderer.dispose()
  }

  private addSceneHelpers(): void {
    const ambient = new AmbientLight('#fffaf2', 1.8)
    const keyLight = new DirectionalLight('#fff6dd', 2.4)
    keyLight.position.set(160, -120, 200)

    const fillLight = new DirectionalLight('#d4e6ff', 1.2)
    fillLight.position.set(-180, 120, 140)

    const grid = new GridHelper(220, 22, '#b99857', '#c8bdab')
    grid.rotation.x = Math.PI / 2

    this.scene.add(ambient, keyLight, fillLight, grid)
  }

  private centerAndFrame(object: Group | Mesh): void {
    const initialBox = new Box3().setFromObject(object)
    const initialCenter = initialBox.getCenter(new Vector3())

    object.position.x -= initialCenter.x
    object.position.y -= initialCenter.y
    object.position.z -= initialBox.min.z

    const groundedBox = new Box3().setFromObject(object)
    const groundedCenter = groundedBox.getCenter(new Vector3())
    const size = groundedBox.getSize(new Vector3())
    const sphere = groundedBox.getBoundingSphere(new Sphere())
    const distance = Math.max(40, sphere.radius * 2.4)
    const target = new Vector3(0, 0, Math.max(size.z * 0.35, groundedCenter.z))

    this.camera.position.set(distance, -distance, target.z + distance * 0.78)
    this.camera.near = Math.max(0.1, sphere.radius / 100)
    this.camera.far = Math.max(500, sphere.radius * 20)
    this.camera.updateProjectionMatrix()

    this.controls.target.copy(target)
    this.controls.update()
  }

  private captureOriginalTransforms(root: Object3D): void {
    this.originalTransforms.clear()

    for (const child of root.children) {
      this.originalTransforms.set(child, {
        position: child.position.clone(),
        quaternion: child.quaternion.clone(),
        scale: child.scale.clone(),
      })
    }
  }

  private resolveInteractiveRoot(root: Group): Object3D {
    if (root.children.length === 1 && root.children[0].children.length > 0) {
      return root.children[0]
    }

    return root
  }

  private handlePointerDown(event: PointerEvent): void {
    if (!this.manipulationEnabled || !this.interactiveRoot || this.transformControls.dragging || this.transformControls.axis) {
      return
    }

    const rect = this.renderer.domElement.getBoundingClientRect()
    this.pointer.x = ((event.clientX - rect.left) / rect.width) * 2 - 1
    this.pointer.y = -((event.clientY - rect.top) / rect.height) * 2 + 1

    this.raycaster.setFromCamera(this.pointer, this.camera)
    const intersections = this.raycaster.intersectObjects(this.interactiveRoot.children, true)
    const hit = intersections[0]?.object

    if (!hit) {
      this.transformControls.detach()
      return
    }

    const target = this.findTopLevelComponent(hit)
    if (!target) {
      this.transformControls.detach()
      return
    }

    this.transformControls.attach(target)
  }

  private findTopLevelComponent(object: Object3D): Object3D | null {
    if (!this.interactiveRoot) {
      return null
    }

    let current: Object3D | null = object
    while (current && current.parent && current.parent !== this.interactiveRoot) {
      current = current.parent
    }

    return current?.parent === this.interactiveRoot ? current : null
  }

  private resize(): void {
    const width = this.container.clientWidth || 1
    const height = this.container.clientHeight || 1
    this.camera.aspect = width / height
    this.camera.updateProjectionMatrix()
    this.renderer.setSize(width, height)
  }

  private renderLoop = (): void => {
    this.controls.update()
    this.renderer.render(this.scene, this.camera)
    requestAnimationFrame(this.renderLoop)
  }
}
