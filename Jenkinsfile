pipeline {
  agent any
  environment {
    TAG = "${env.GIT_COMMIT ? env.GIT_COMMIT.take(7) : 'dev'}"
    NS = "idea-validator"
  }
  stages {
    stage('Build') {
      steps {
        sh '''
          for svc in gateway ui profile orchestrator scouts tools kb analyst ideation validators scorer verdict critic agentops; do
            docker build -t ${svc}:${TAG} services/${svc}
          done
        '''
      }
    }
    stage('Push') {
      steps { sh './scripts/push_images.sh $TAG' }
    }
    stage('Deploy') {
      steps {
        sh '''
          kubectl apply -f k8s/namespace.yaml
          kubectl apply -f k8s/
          for svc in gateway ui profile orchestrator scouts tools kb analyst ideation validators scorer verdict critic agentops; do
            kubectl set image deploy/${svc} ${svc}=registry/${svc}:${TAG} -n ${NS} || true
          done
        '''
      }
    }
    stage('Smoke') {
      steps { sh './scripts/smoke_test.sh' }
    }
    stage('Eval') {
      when { triggeredBy 'TimerTrigger' }
      steps { sh 'kubectl apply -f k8s/eval-job.yaml && ./scripts/check_eval.sh' }
    }
  }
  post {
    failure { echo 'Pipeline failed, nothing promoted' }
  }
}
